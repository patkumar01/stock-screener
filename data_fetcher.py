"""Batched data fetching from yfinance with caching and rate-limit safety."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional

import pandas as pd
import yfinance as yf

from indicators import compute_indicators_for_ticker

# How many tickers to download in a single yfinance batch (price history)
HISTORY_BATCH_SIZE = 50

# How many `info` calls to run in parallel (P/E lookup)
INFO_MAX_WORKERS = 8

# History window: enough for 20-day vol avg + 14-period RSI to stabilize
HISTORY_PERIOD = "3mo"


def fetch_history_batch(tickers: List[str]) -> Dict[str, pd.DataFrame]:
    """Download price history for a batch of tickers in a single HTTP call."""
    if not tickers:
        return {}

    try:
        data = yf.download(
            tickers=tickers,
            period=HISTORY_PERIOD,
            interval="1d",
            group_by="ticker",
            auto_adjust=True,
            threads=True,
            progress=False,
        )
    except Exception as e:
        print(f"[data_fetcher] batch download failed: {e}")
        return {ticker: pd.DataFrame() for ticker in tickers}

    result: Dict[str, pd.DataFrame] = {}
    if len(tickers) == 1:
        result[tickers[0]] = data if isinstance(data, pd.DataFrame) else pd.DataFrame()
        return result

    for ticker in tickers:
        try:
            if isinstance(data.columns, pd.MultiIndex) and ticker in data.columns.get_level_values(0):
                df = data[ticker].dropna(how="all")
                result[ticker] = df
            else:
                result[ticker] = pd.DataFrame()
        except Exception:
            result[ticker] = pd.DataFrame()

    return result


def fetch_pe_ratio(ticker: str) -> Optional[float]:
    """Fetch trailing P/E for a single ticker. Returns None if unavailable."""
    try:
        t = yf.Ticker(ticker)
        info = t.info or {}
        pe = info.get("trailingPE")
        if pe is None or pe <= 0:
            return None
        return float(pe)
    except Exception:
        return None


def fetch_pe_batch(tickers: List[str]) -> Dict[str, Optional[float]]:
    """Concurrently fetch P/E for many tickers."""
    out: Dict[str, Optional[float]] = {}
    with ThreadPoolExecutor(max_workers=INFO_MAX_WORKERS) as ex:
        futures = {ex.submit(fetch_pe_ratio, t): t for t in tickers}
        for fut in as_completed(futures):
            t = futures[fut]
            try:
                out[t] = fut.result()
            except Exception:
                out[t] = None
    return out


def fetch_company_name(ticker: str) -> str:
    """Best-effort short name for display."""
    try:
        info = yf.Ticker(ticker).info or {}
        return info.get("shortName") or info.get("longName") or ticker
    except Exception:
        return ticker


def scan_universe(
    tickers: List[str],
    progress_callback=None,
) -> pd.DataFrame:
    """Scan a list of tickers and return a DataFrame of metrics per ticker.

    Columns: ticker, current_price, pe, volume_ratio, rsi, latest_volume.
    Tickers with missing data are included with NaN values; the screener will drop them.
    """
    rows: List[dict] = []
    total = len(tickers)
    processed = 0

    # Step 1: fetch history in batches (fast — one HTTP call per batch)
    history_map: Dict[str, pd.DataFrame] = {}
    for i in range(0, total, HISTORY_BATCH_SIZE):
        batch = tickers[i : i + HISTORY_BATCH_SIZE]
        history_map.update(fetch_history_batch(batch))
        processed = min(i + HISTORY_BATCH_SIZE, total)
        if progress_callback:
            progress_callback(processed, total, phase="history")
        time.sleep(0.2)  # gentle pacing

    # Step 2: fetch P/E concurrently for all tickers
    pe_map = fetch_pe_batch(tickers)
    if progress_callback:
        progress_callback(total, total, phase="pe")

    # Step 3: compute indicators and assemble rows
    for ticker in tickers:
        hist = history_map.get(ticker, pd.DataFrame())
        ind = compute_indicators_for_ticker(hist)
        rows.append(
            {
                "ticker": ticker,
                "current_price": ind["current_price"],
                "pe": pe_map.get(ticker),
                "volume_ratio": ind["volume_ratio"],
                "rsi": ind["rsi"],
                "latest_volume": ind["latest_volume"],
            }
        )

    return pd.DataFrame(rows)
