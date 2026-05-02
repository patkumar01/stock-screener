"""Loads ticker universes for screening."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
NIFTY500_CSV = DATA_DIR / "nifty500.csv"
SP500_CSV = DATA_DIR / "sp500.csv"

WIKIPEDIA_SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"


def load_nifty500() -> List[str]:
    """Load Nifty 500 tickers from bundled CSV."""
    if not NIFTY500_CSV.exists():
        raise FileNotFoundError(f"Missing {NIFTY500_CSV}")
    df = pd.read_csv(NIFTY500_CSV)
    return df["Symbol"].dropna().str.strip().tolist()


def load_sp500(force_refresh: bool = False) -> List[str]:
    """Load S&P 500 tickers, fetching from Wikipedia on first run.

    Yahoo Finance uses '-' instead of '.' in ticker symbols (e.g., BRK-B not BRK.B).
    """
    if SP500_CSV.exists() and not force_refresh:
        df = pd.read_csv(SP500_CSV)
        return df["Symbol"].dropna().str.strip().tolist()

    # Fetch from Wikipedia
    try:
        tables = pd.read_html(WIKIPEDIA_SP500_URL)
        df = tables[0]
        symbols = df["Symbol"].astype(str).str.replace(".", "-", regex=False).str.strip()
        symbols = symbols.dropna().tolist()
        # Cache to disk
        DATA_DIR.mkdir(exist_ok=True)
        pd.DataFrame({"Symbol": symbols}).to_csv(SP500_CSV, index=False)
        return symbols
    except Exception as e:
        # Fallback to a minimal hardcoded list if Wikipedia fetch fails
        print(f"[universes] Wikipedia fetch failed: {e}; using fallback list")
        fallback = [
            "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B",
            "JPM", "V", "JNJ", "WMT", "PG", "UNH", "HD", "MA", "BAC", "DIS",
            "ADBE", "CRM", "NFLX", "PFE", "KO", "PEP", "TMO", "CSCO", "ABT",
            "MRK", "AVGO", "COST", "MCD", "CVX", "XOM", "ACN", "DHR", "LLY",
            "ABBV", "WFC", "TXN", "NKE", "NEE", "ORCL", "PM", "MS", "MDT",
            "RTX", "INTC", "AMD", "QCOM", "GS", "HON", "UNP", "AMGN", "CAT",
            "LOW", "BA", "DE", "BLK", "AXP", "SPGI", "PLD", "GE", "T", "VZ",
            "C", "IBM", "MMM", "GILD", "BKNG", "ELV", "MDLZ", "ADP", "ISRG",
            "TGT", "CVS", "MO", "REGN", "PYPL", "SCHW", "USB", "PNC", "DUK",
            "SO", "ZTS", "BDX", "EOG", "CME", "SLB", "ICE", "EQIX", "AON",
        ]
        return fallback


def get_universe(market: str) -> List[str]:
    """Returns list of yfinance-compatible tickers for the given market."""
    market = market.upper()
    if market in ("NSE", "INDIA", "NIFTY", "NIFTY500"):
        return load_nifty500()
    if market in ("NYSE", "US", "SP500", "S&P500"):
        return load_sp500()
    raise ValueError(f"Unknown market: {market}")


if __name__ == "__main__":
    nse = load_nifty500()
    print(f"Nifty 500: {len(nse)} tickers (first 5: {nse[:5]})")
    us = load_sp500()
    print(f"S&P 500:   {len(us)} tickers (first 5: {us[:5]})")
