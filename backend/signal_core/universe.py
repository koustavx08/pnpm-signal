"""NSE universe (Nifty 50 plus a few extras) with aliases for entity matching.

`find_entities` resolves how people actually write company names ("HUL", "L&T", "SBI").
Companies outside this table are still processed by the pipeline (as OTHER:<name>) and
shown as outside the watchlist; they are never silently ignored.
"""

from __future__ import annotations

import re

# (canonical name, yfinance ticker, sector, aliases)
_TABLE: list[tuple[str, str, str, list[str]]] = [
    ("Reliance Industries", "RELIANCE.NS", "Energy", ["Reliance", "RIL", "Reliance Jio"]),
    ("Tata Consultancy Services", "TCS.NS", "IT", ["TCS"]),
    ("HDFC Bank", "HDFCBANK.NS", "Financials", ["HDFCBANK", "HDFC Bank Ltd"]),
    ("ICICI Bank", "ICICIBANK.NS", "Financials", ["ICICIBANK"]),
    ("Infosys", "INFY.NS", "IT", ["Infosys Ltd", "INFY"]),
    ("Hindustan Unilever", "HINDUNILVR.NS", "FMCG", ["HUL", "Hindustan Unilever Ltd"]),
    ("ITC", "ITC.NS", "FMCG", ["ITC Ltd"]),
    ("State Bank of India", "SBIN.NS", "Financials", ["SBI", "SBIN"]),
    ("Bharti Airtel", "BHARTIARTL.NS", "Telecom", ["Airtel"]),
    ("Kotak Mahindra Bank", "KOTAKBANK.NS", "Financials", ["Kotak Bank", "Kotak Mahindra"]),
    ("Larsen & Toubro", "LT.NS", "Industrials", ["L&T", "Larsen and Toubro"]),
    ("Axis Bank", "AXISBANK.NS", "Financials", []),
    ("Bajaj Finance", "BAJFINANCE.NS", "Financials", ["Bajaj Finance Ltd"]),
    ("Asian Paints", "ASIANPAINT.NS", "Consumer", []),
    ("Maruti Suzuki", "MARUTI.NS", "Auto", ["Maruti"]),
    ("Sun Pharma", "SUNPHARMA.NS", "Pharma", ["Sun Pharmaceutical"]),
    ("Titan", "TITAN.NS", "Consumer", ["Titan Company"]),
    ("HCL Technologies", "HCLTECH.NS", "IT", ["HCLTech", "HCL Tech"]),
    ("UltraTech Cement", "ULTRACEMCO.NS", "Materials", ["UltraTech"]),
    ("NTPC", "NTPC.NS", "Utilities", []),
    ("Power Grid", "POWERGRID.NS", "Utilities", ["Power Grid Corporation", "PGCIL"]),
    ("Tata Steel", "TATASTEEL.NS", "Materials", []),
    ("Mahindra & Mahindra", "M&M.NS", "Auto", ["M&M"]),
    ("Wipro", "WIPRO.NS", "IT", []),
    ("Tech Mahindra", "TECHM.NS", "IT", []),
    ("Nestle India", "NESTLEIND.NS", "FMCG", ["Nestle"]),
    ("Bajaj Finserv", "BAJAJFINSV.NS", "Financials", []),
    ("Adani Enterprises", "ADANIENT.NS", "Industrials", ["Adani Ent"]),
    ("Adani Ports", "ADANIPORTS.NS", "Industrials", ["Adani Ports and SEZ"]),
    ("JSW Steel", "JSWSTEEL.NS", "Materials", []),
    ("Tata Motors", "TMPV.NS", "Auto", ["Tata Motors Passenger Vehicles"]),
    ("Coal India", "COALINDIA.NS", "Energy", []),
    ("ONGC", "ONGC.NS", "Energy", ["Oil and Natural Gas Corporation"]),
    ("IndusInd Bank", "INDUSINDBK.NS", "Financials", []),
    ("Grasim", "GRASIM.NS", "Materials", ["Grasim Industries"]),
    ("Cipla", "CIPLA.NS", "Pharma", []),
    ("Dr Reddy's", "DRREDDY.NS", "Pharma", ["Dr. Reddy's", "Dr Reddys", "Dr Reddy's Laboratories"]),
    ("Eicher Motors", "EICHERMOT.NS", "Auto", ["Royal Enfield"]),
    ("Hero MotoCorp", "HEROMOTOCO.NS", "Auto", ["Hero Moto"]),
    ("Britannia", "BRITANNIA.NS", "FMCG", ["Britannia Industries"]),
    ("Apollo Hospitals", "APOLLOHOSP.NS", "Healthcare", []),
    ("Hindalco", "HINDALCO.NS", "Materials", ["Hindalco Industries"]),
    ("SBI Life", "SBILIFE.NS", "Financials", ["SBI Life Insurance"]),
    ("HDFC Life", "HDFCLIFE.NS", "Financials", ["HDFC Life Insurance"]),
    ("Divi's Laboratories", "DIVISLAB.NS", "Pharma", ["Divis Labs", "Divi's Labs"]),
    ("Tata Consumer Products", "TATACONSUM.NS", "FMCG", ["Tata Consumer"]),
    ("BPCL", "BPCL.NS", "Energy", ["Bharat Petroleum"]),
    ("Shriram Finance", "SHRIRAMFIN.NS", "Financials", []),
    ("Trent", "TRENT.NS", "Consumer", []),
    ("DLF", "DLF.NS", "Realty", []),
]

UNIVERSE: dict[str, str] = {name: ticker for name, ticker, _, _ in _TABLE}
SECTOR: dict[str, str] = {ticker: sector for _, ticker, sector, _ in _TABLE}
NAME_OF: dict[str, str] = {ticker: name for name, ticker, _, _ in _TABLE}
TICKERS: list[str] = [t for _, t, _, _ in _TABLE]


def _compile() -> list[tuple[re.Pattern, str, str, int]]:
    out = []
    for name, ticker, _, aliases in _TABLE:
        for alias in {name, *aliases}:
            flags = 0 if len(alias) <= 4 else re.IGNORECASE  # short tickers/acronyms are case-sensitive ("ITC", not "it c")
            pat = re.compile(r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])", flags)
            out.append((pat, name, ticker, len(alias)))
    return out


_PATTERNS = _compile()


def find_entities(text: str) -> list[tuple[str, str]]:
    """Companies mentioned in `text` as (canonical name, ticker). Longest match wins on overlaps."""
    hits: list[tuple[int, int, int, str, str]] = []
    for pat, name, ticker, n in _PATTERNS:
        hits.extend((m.start(), m.end(), n, name, ticker) for m in pat.finditer(text))
    hits.sort(key=lambda h: (-h[2], h[0]))
    taken: list[tuple[int, int]] = []
    found: dict[str, str] = {}
    for s, e, _, name, ticker in hits:
        if any(s < te and e > ts for ts, te in taken):
            continue
        taken.append((s, e))
        found.setdefault(name, ticker)
    return list(found.items())


def resolve_entity(name: str) -> tuple[str, str]:
    """Map a company name as written to (canonical name, ticker); unknown names become OTHER:<name>."""
    if name.strip().lower() in {"macro", "rbi", "economy"}:
        return "Macro", "MACRO"
    hit = find_entities(name)
    if hit:
        return hit[0]
    clean = re.sub(r"\s+", " ", name).strip()[:60]
    return clean, f"OTHER:{clean}"
