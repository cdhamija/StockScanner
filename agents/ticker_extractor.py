"""Extracts stock tickers from free-form news text."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

# Common English / market words that look like tickers but aren't.
_STOPWORDS = {
    "A", "I", "AM", "PM", "CEO", "CFO", "COO", "USA", "US", "UK", "EU", "IPO",
    "ETF", "GDP", "CPI", "PPI", "FED", "FOMC", "ECB", "Q1", "Q2", "Q3", "Q4",
    "EPS", "PE", "PEG", "API", "AI", "ML", "EV", "ESG", "NYSE", "SEC", "FDA",
    "DOW", "SP", "NASDAQ", "WSJ", "CNBC", "MW", "NEW", "YORK", "AN", "ON",
    "AT", "TO", "OF", "IN", "IS", "IT", "OR", "BE", "BY", "FOR", "THE", "AND",
    "NOT", "BUT", "ALL", "ANY", "CAN", "HAS", "HAD", "HER", "HIS", "HIM",
    "WHO", "WHY", "HOW", "NOW", "OUT", "OWN", "SO", "SEE", "WAS", "WERE",
    "WILL", "WITH", "WE", "YOU", "ONE", "TWO", "NEWS", "MARKET", "STOCK",
    "STOCKS", "SHARES", "BUY", "SELL", "HOLD", "UP", "DOWN", "OFF", "HIGH",
    "LOW", "NEAR", "OVER", "UNDER", "MORE", "LESS", "MOST", "MUCH", "BEST",
    "WORST", "GOOD", "BAD", "BIG", "SMALL", "DAY", "WEEK", "YEAR", "TIME",
    "CEO", "JPM", "PLC", "INC", "CORP", "LTD", "LLC", "CO", "EST", "GMT",
    "ET", "ST",
}

_TICKER_PATTERNS = [
    re.compile(r"\(([A-Z]{1,5}):\s*([A-Z]{1,5})\)"),    # (NASDAQ: AAPL) → AAPL
    re.compile(r"\(([A-Z]{1,5})\)"),                     # (AAPL)
    re.compile(r"\$([A-Z]{1,5})\b"),                     # $AAPL
    re.compile(r"\bNYSE:\s*([A-Z]{1,5})\b"),
    re.compile(r"\bNASDAQ:\s*([A-Z]{1,5})\b"),
]

# Bare-uppercase fallback; used only when no parenthesized ticker was found.
_BARE_TICKER = re.compile(r"\b([A-Z]{2,5})\b")


@lru_cache(maxsize=1)
def _known_tickers() -> set[str]:
    """Load a small built-in universe of well-known US tickers.

    The list is intentionally compact so the scanner works offline; it can be
    extended by dropping a newline-delimited file at data/tickers.txt.
    """
    defaults = {
        "AAPL", "MSFT", "AMZN", "GOOGL", "GOOG", "META", "TSLA", "NVDA", "AMD",
        "INTC", "NFLX", "DIS", "BA", "JPM", "BAC", "WFC", "GS", "MS", "C",
        "V", "MA", "PYPL", "SQ", "SHOP", "CRM", "ORCL", "IBM", "CSCO", "QCOM",
        "AVGO", "TXN", "MU", "ADBE", "NOW", "SNOW", "PLTR", "UBER", "LYFT",
        "ABNB", "COIN", "HOOD", "RBLX", "DDOG", "NET", "ZM", "DOCU", "ROKU",
        "PINS", "SNAP", "SPOT", "TTD", "U", "PATH", "AI", "SMCI", "ARM",
        "TSM", "ASML", "MRVL", "WMT", "TGT", "COST", "HD", "LOW", "NKE",
        "SBUX", "MCD", "KO", "PEP", "PG", "JNJ", "PFE", "MRK", "LLY", "ABBV",
        "UNH", "CVS", "TMO", "ABT", "DHR", "BMY", "GILD", "AMGN", "BIIB",
        "XOM", "CVX", "COP", "SLB", "OXY", "EOG", "PSX", "VLO", "MPC",
        "F", "GM", "RIVN", "LCID", "NIO", "XPEV", "LI", "STLA", "TM", "HMC",
        "CAT", "DE", "GE", "HON", "MMM", "RTX", "LMT", "NOC", "GD",
        "T", "VZ", "TMUS", "CMCSA", "CHTR", "DISH",
        "BABA", "JD", "PDD", "BIDU", "NTES", "TCEHY",
        "SPY", "QQQ", "DIA", "IWM", "VTI", "VOO", "ARKK",
        "GLD", "SLV", "USO", "TLT", "HYG",
        "BRK", "BRKB", "BLK", "AXP", "SCHW", "COF",
        "ADP", "ADSK", "INTU", "FISV", "PANW", "CRWD", "ZS", "OKTA", "MDB",
    }
    data_file = Path(__file__).resolve().parent.parent / "data" / "tickers.txt"
    if data_file.exists():
        for line in data_file.read_text().splitlines():
            token = line.strip().upper()
            if token and token.isalpha():
                defaults.add(token)
    return defaults


def extract_tickers(text: str) -> list[str]:
    """Extract likely ticker symbols from a piece of news text."""
    if not text:
        return []

    found: list[str] = []

    # Strong patterns first — anything in parens or prefixed with $ / NYSE:
    for pat in _TICKER_PATTERNS:
        for match in pat.finditer(text):
            # Parenthesized (EXCH: TICKER) has two groups; take the last one.
            ticker = match.groups()[-1]
            if ticker and ticker not in _STOPWORDS:
                found.append(ticker)

    # Bare fallback limited to known tickers so we don't capture random words.
    known = _known_tickers()
    for match in _BARE_TICKER.finditer(text):
        token = match.group(1)
        if token in known and token not in _STOPWORDS:
            found.append(token)

    # Dedupe while preserving order.
    seen: set[str] = set()
    result: list[str] = []
    for t in found:
        if t not in seen:
            seen.add(t)
            result.append(t)
    return result
