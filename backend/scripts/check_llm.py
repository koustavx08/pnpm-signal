"""Check the LLM connection: python scripts/check_llm.py

Reads GROQ_API_KEY / LLM_MODEL / LLM_BASE_URL from the environment or backend/.env.
Never prints the key.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from signal_core.llm_client import ChatClient, LLMError, load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
c = ChatClient.from_env()
if c is None:
    sys.exit("No key found. Put GROQ_API_KEY=... in backend/.env (see .env.example).")
print("endpoint:", c.base_url, "| model:", c.model)
try:
    models = c.list_models()
    print(f"{len(models)} models available")
    if c.model not in models:
        print(f"WARNING: model '{c.model}' not in the list. Pick one and set LLM_MODEL. Some options:")
        for m in models[:15]:
            print("  ", m)
    out = c.chat_json("Reply with JSON only.", 'Return {"ok": true, "word": "ready"}')
    print("chat test:", out, "| usage:", c.usage)
except LLMError as e:
    sys.exit(f"FAILED: {e}")
