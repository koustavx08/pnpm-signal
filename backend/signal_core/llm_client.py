"""Minimal OpenAI-compatible chat client (NVIDIA NIM by default; also works with Groq,
Gemini's OpenAI endpoint, OpenRouter or Ollama by changing LLM_BASE_URL).

Configuration comes from environment variables or a local .env file, never from code:
  NVIDIA_API_KEY (or LLM_API_KEY / GROQ_API_KEY), LLM_MODEL, LLM_BASE_URL
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

import httpx

from .stability import CircuitBreaker

DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_MODEL = (
    "minimaxai/minimax-m3.1-flash"  # verify with scripts/check_llm.py: provider model names change (gpt-oss-120b is gone from NIM)
)


class LLMError(RuntimeError):
    pass


class RateLimiter:
    """Sliding-window limiter shared by every thread/clone of a client. NVIDIA's free tier allows 14 requests/min,
    so callers block here instead of being rejected (a rejected call costs a request and falls back to a slower model)."""

    def __init__(self, per_minute: float):
        self.n, self.lock = max(1, int(per_minute)), threading.Lock()
        self.stamps: list[float] = []

    def acquire(self) -> None:
        while True:
            with self.lock:
                now = time.monotonic()
                self.stamps = [t for t in self.stamps if now - t < 60.0]
                if len(self.stamps) < self.n:
                    self.stamps.append(now)
                    return
                wait = 60.0 - (now - self.stamps[0])
            time.sleep(max(0.05, wait))


def load_dotenv(*paths: str | Path) -> None:
    """Tiny .env loader (no dependency). Existing environment variables win."""
    for p in paths:
        f = Path(p)
        if not f.is_file():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class ChatClient:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        *,
        timeout: float = 90.0,
        max_retries: int = 3,
        backoff: float = 1.5,
        transport: httpx.BaseTransport | None = None,
        fallbacks: list[str] | None = None,
        rpm: float | None = None,
    ):
        # reasoning models (Kimi, GLM) take 20-50s per call, so the timeout is generous; fallbacks are tried in order
        self.model, self.base_url = model, base_url.rstrip("/")
        self.fallbacks = [m for m in (fallbacks or []) if m != model]
        self.last_model = model
        self.limiter = RateLimiter(rpm) if rpm else None  # None = unlimited (tests, paid tiers)
        self.max_retries, self.backoff = max_retries, backoff
        self.breakers: dict[str, CircuitBreaker] = {}  # per model, so one that is down does not block the others
        self._http = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=10.0), transport=transport, headers={"Authorization": f"Bearer {api_key}"}
        )
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "errors": 0}

    @classmethod
    def from_env(cls) -> ChatClient | None:
        key = os.getenv("NVIDIA_API_KEY") or os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY")
        if not key:
            return None
        fb = [m.strip() for m in os.getenv("LLM_FALLBACK_MODELS", "").split(",") if m.strip()]
        rpm = float(os.getenv("LLM_RPM", "12"))  # NVIDIA free tier is 14/min; keep a margin. 0 = unlimited
        return cls(key, os.getenv("LLM_MODEL", DEFAULT_MODEL), os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL), fallbacks=fb, rpm=rpm or None)

    def with_model(self, model: str) -> ChatClient:
        """Same endpoint and key, different primary model (e.g. a fast one for extraction)."""
        c = ChatClient.__new__(ChatClient)
        c.__dict__.update(self.__dict__)
        c.model, c.last_model = model, model
        c.fallbacks = [m for m in self.fallbacks if m != model]
        c.usage = self.usage  # shared counters
        return c

    def list_models(self) -> list[str]:
        r = self._http.get(f"{self.base_url}/models")
        if r.status_code != 200:
            raise LLMError(f"models request failed: {r.status_code}")
        return sorted(m["id"] for m in r.json().get("data", []))

    def chat_json(self, system: str, user: str, max_tokens: int = 900) -> dict:
        """Try the main model, then each fallback; raises LLMError only if all fail."""
        err: LLMError | None = None
        for m in [self.model, *self.fallbacks]:
            breaker = self.breakers.setdefault(m, CircuitBreaker(failures=3, reset_s=60))
            if not breaker.allows():
                err = err or LLMError(f"{m} is paused after repeated failures")
                continue
            try:
                out = self._chat_json(m, system, user, max_tokens)
            except LLMError as e:
                breaker.failed()
                err = e
                continue
            breaker.succeeded()
            self.last_model = m
            return out
        raise err or LLMError("no model configured")

    def _chat_json(self, model: str, system: str, user: str, max_tokens: int) -> dict:
        # reasoning models spend tokens thinking before the JSON: a cap is only a ceiling, so leave headroom
        max_tokens += 2500
        body = {
            "model": model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"
        last = ""
        for attempt in range(self.max_retries + 1):
            if self.limiter:
                self.limiter.acquire()
            try:
                r = self._http.post(f"{self.base_url}/chat/completions", json=body)
            except httpx.HTTPError as e:
                last = f"network error: {type(e).__name__}"
            else:
                if r.status_code == 200:
                    data = r.json()
                    u = data.get("usage") or {}
                    self.usage["calls"] += 1
                    self.usage["prompt_tokens"] += int(u.get("prompt_tokens", 0))
                    self.usage["completion_tokens"] += int(u.get("completion_tokens", 0))
                    try:
                        return _parse_json(data["choices"][0]["message"]["content"])
                    except (KeyError, IndexError, ValueError) as e:
                        last = f"unparseable response: {e}"
                elif r.status_code in (429, 500, 502, 503, 504):
                    last = f"http {r.status_code}"
                else:
                    self.usage["errors"] += 1
                    raise LLMError(f"http {r.status_code}: {r.text[:200]}")
            if attempt < self.max_retries:
                time.sleep(self.backoff * (2**attempt))
        self.usage["errors"] += 1
        raise LLMError(last or "failed")


class PromptGuard:
    """Hosted open-weight injection classifier (e.g. Meta Prompt Guard 2 on Groq). Extra layer only; off unless LLM_GUARD_MODEL is set.

    Fails open: if the call errors we return None and rely on the deterministic scanner.
    It reliably flags blunt attacks but can miss polite or indirect ones.
    """

    def __init__(self, client: ChatClient, model: str | None = None):
        self.client = client
        self.model = model or os.getenv("LLM_GUARD_MODEL", "")
        self.errors = 0

    def score(self, text: str) -> float | None:
        try:
            if self.client.limiter:
                self.client.limiter.acquire()
            r = self.client._http.post(
                f"{self.client.base_url}/chat/completions",
                json={"model": self.model, "messages": [{"role": "user", "content": text[:2000]}]},
            )
            if r.status_code != 200:
                raise ValueError(r.status_code)
            return float(r.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            self.errors += 1
            return None


def _parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    obj = json.loads(t)
    if not isinstance(obj, dict):
        raise ValueError("expected a JSON object")
    return obj
