"""Small NSE universe used for entity matching and the demo watchlist."""

UNIVERSE: dict[str, str] = {
    "Reliance Industries": "RELIANCE.NS",
    "HDFC Bank": "HDFCBANK.NS",
    "ICICI Bank": "ICICIBANK.NS",
    "State Bank of India": "SBIN.NS",
    "Infosys": "INFY.NS",
    "Tata Consultancy Services": "TCS.NS",
    "Bajaj Finance": "BAJFINANCE.NS",
    "Larsen & Toubro": "LT.NS",
    "ITC": "ITC.NS",
    "Hindustan Unilever": "HINDUNILVR.NS",
    "Tata Motors": "TMPV.NS",  # Tata Motors Passenger Vehicles (post-demerger; TATAMOTORS.NS no longer resolves)
    "Sun Pharma": "SUNPHARMA.NS",
    "Adani Enterprises": "ADANIENT.NS",
    "DLF": "DLF.NS",
    "Maruti Suzuki": "MARUTI.NS",
}

SECTOR: dict[str, str] = {
    "RELIANCE.NS": "Energy", "HDFCBANK.NS": "Financials", "ICICIBANK.NS": "Financials",
    "SBIN.NS": "Financials", "INFY.NS": "IT", "TCS.NS": "IT", "BAJFINANCE.NS": "Financials",
    "LT.NS": "Industrials", "ITC.NS": "FMCG", "HINDUNILVR.NS": "FMCG", "TMPV.NS": "Auto",
    "SUNPHARMA.NS": "Pharma", "ADANIENT.NS": "Industrials", "DLF.NS": "Realty", "MARUTI.NS": "Auto",
}
