"""Automatic news and filings fetcher (RSS), feeding the same quarantine as manual items.

Sources: Google News RSS per company, RBI press releases, SEBI releases, major Indian business press.
Everything fetched is untrusted text: it goes through scanner -> ledger -> extractor -> trust filter.
Trust tier comes from the item's real publisher domain, never from anything the item says about itself.
Falls back to the last cached fetch if the network is down.
"""

from __future__ import annotations

import contextlib
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus, urlparse

import httpx

from .models import Tier
from .universe import NAME_OF

_UA = {"User-Agent": "Mozilla/5.0 (compatible; SignalResearchDesk/0.1; education)"}
MAX_BYTES = 2_000_000
CACHE = Path(__file__).resolve().parents[1] / ".cache" / "news.json"

TIER1 = {"rbi.org.in", "sebi.gov.in", "nseindia.com", "bseindia.com", "pib.gov.in", "mca.gov.in"}
TIER2 = {
    "reuters.com",
    "bloomberg.com",
    "economictimes.indiatimes.com",
    "livemint.com",
    "business-standard.com",
    "thehindu.com",
    "thehindubusinessline.com",
    "moneycontrol.com",
    "financialexpress.com",
    "ndtvprofit.com",
    "cnbctv18.com",
    "ft.com",
    "wsj.com",
    "indianexpress.com",
    "timesofindia.indiatimes.com",
    "hindustantimes.com",
}
TIER3 = {"news.google.com", "finance.yahoo.com", "investing.com", "marketscreener.com", "tradingview.com"}
TIER4 = {"twitter.com", "x.com", "reddit.com", "t.me", "telegram.me", "facebook.com", "youtube.com", "stocktwits.com"}

GENERAL_FEEDS = [
    ("rbi.org.in", "https://www.rbi.org.in/pressreleases_rss.xml"),
    ("sebi.gov.in", "https://www.sebi.gov.in/sebirss.xml"),
    ("economictimes.indiatimes.com", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"),
    ("moneycontrol.com", "https://www.moneycontrol.com/rss/business.xml"),
]


def domain(host_or_url: str) -> str:
    h = urlparse(host_or_url if "//" in host_or_url else "//" + host_or_url).hostname or ""
    return h.removeprefix("www.").lower()


def tier_for(dom: str) -> Tier:
    d = dom.lower()
    for s, t in ((TIER1, Tier.EXCHANGE), (TIER2, Tier.MAJOR_NEWS), (TIER3, Tier.AGGREGATOR), (TIER4, Tier.SOCIAL)):
        if any(d == x or d.endswith("." + x) for x in s):
            return t
    return Tier.UNKNOWN


@dataclass
class NewsItem:
    source: str  # publisher domain
    tier: int
    title: str
    text: str
    url: str
    published: str
    uid: str


def _clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or "")).replace("#39;", "'").replace("&amp;", "&")
    if "â" in s or "Ã" in s:  # UTF-8 that was decoded as latin-1 upstream ("â¹" for the rupee sign)
        with contextlib.suppress(UnicodeEncodeError, UnicodeDecodeError):
            s = s.encode("cp1252", errors="ignore").decode("utf-8", errors="ignore") if "â‚" in s else s.encode("latin-1").decode("utf-8")
    return re.sub(r"\s+", " ", s).strip()


_JUNK = re.compile(r"(share|stock)\s*(/\s*stock\s*)?price\s*(live\s*)?(today)?|stock price, news, quote|quote and history|live today", re.I)


def parse_rss(xml_bytes: bytes, default_source: str) -> list[NewsItem]:
    if len(xml_bytes) > MAX_BYTES or b"<!DOCTYPE" in xml_bytes[:2000].upper() or b"<!ENTITY" in xml_bytes.upper():
        return []  # refuse oversized feeds and entity-expansion tricks
    try:
        root = ET.fromstring(xml_bytes.lstrip(b"\xef\xbb\xbf"))  # noqa: S314 (DOCTYPE/ENTITY and oversize are refused above)
    except ET.ParseError:
        return []
    out = []
    for it in root.iter("item"):
        title = _clean(it.findtext("title") or "")
        link = (it.findtext("link") or "").strip()
        src_el = it.find("source")
        src_url = src_el.get("url") if src_el is not None else None
        pub_dom = domain(src_url) if src_url else domain(link) or default_source
        if default_source != "news.google.com":
            pub_dom = default_source
        else:
            # Google News headlines read "Headline - Publisher"; strip the suffix, the real publisher is in <source>
            title = re.sub(r"\s+-\s+[^-]{2,40}$", "", title)
        desc = "" if default_source == "news.google.com" else _clean(it.findtext("description") or "")
        if len(title) < 15 or _JUNK.search(title):
            continue  # quote pages, not news
        text = title if title.endswith((".", "!", "?")) else title + "."
        if desc and desc.lower() not in title.lower():
            text += " " + desc[:600]
        pub = it.findtext("pubDate") or ""
        with contextlib.suppress(TypeError, ValueError):
            pub = parsedate_to_datetime(pub).isoformat()
        try:
            if (datetime.now(UTC) - datetime.fromisoformat(pub)).days > 14:
                continue  # stale
        except (TypeError, ValueError):
            pass
        uid = hashlib.sha1((pub_dom + title.lower()).encode(), usedforsecurity=False).hexdigest()[:16]
        out.append(NewsItem(pub_dom, int(tier_for(pub_dom)), title, text, link, pub, uid))
    return out


def _get(url: str) -> bytes:
    r = httpx.get(url, headers=_UA, timeout=12, follow_redirects=True)
    r.raise_for_status()
    return r.content


def fetch_company(name: str, limit: int = 5) -> list[NewsItem]:
    url = f"https://news.google.com/rss/search?q={quote_plus(name + ' when:7d')}&hl=en-IN&gl=IN&ceid=IN:en"
    return parse_rss(_get(url), "news.google.com")[:limit]


def fetch_general(limit: int = 8) -> list[NewsItem]:
    out: list[NewsItem] = []
    for dom, url in GENERAL_FEEDS:
        try:
            out += parse_rss(_get(url), dom)[:limit]
        except Exception:
            continue
    return out


def fetch_all(tickers: list[str], per_company: int = 4) -> tuple[list[NewsItem], str]:
    """Returns (items, mode) where mode is 'live' or 'cache'."""
    names = [NAME_OF.get(t, t) for t in tickers]
    items: list[NewsItem] = []
    ok = False
    try:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for res in ex.map(lambda n: _safe(fetch_company, n, per_company), names):
                items += res
        items += _safe(fetch_general)
        ok = bool(items)
    except Exception:
        pass
    seen, uniq = set(), []
    for i in items:
        if i.uid not in seen:
            seen.add(i.uid)
            uniq.append(i)
    if ok:
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps([asdict(i) for i in uniq]), encoding="utf-8")
        return uniq, "live"
    if CACHE.exists():
        return [NewsItem(**d) for d in json.loads(CACHE.read_text(encoding="utf-8"))], "cache"
    return [], "none"


def _safe(f: Callable[..., list[NewsItem]], *a: object) -> list[NewsItem]:
    try:
        return f(*a)
    except Exception:
        return []
