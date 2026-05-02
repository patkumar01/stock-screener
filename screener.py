"""Filter and rank stocks based on P/E, volume spike, and RSI."""
from __future__ import annotations

import numpy as np
import pandas as pd

from data_fetcher import scan_universe
from universes import get_universe


def _minmax(s: pd.Series) -> pd.Series:
    """Min-max normalize, returning 0.5 for constant series."""
    s = s.astype(float)
    lo, hi = s.min(), s.max()
    if pd.isna(lo) or pd.isna(hi) or hi == lo:
        return pd.Series(0.5, index=s.index)
    return (s - lo) / (hi - lo)


def compute_score(df: pd.DataFrame) -> pd.Series:
    """Composite score: 0.5*vol_ratio + 0.3*rsi + 0.2*(1/pe), all min-max normalized.

    Higher is better. Operates on already-filtered survivors.
    """
    if df.empty:
        return pd.Series(dtype=float)

    vol_n = _minmax(df["volume_ratio"])
    rsi_n = _minmax(df["rsi"])
    inv_pe = 1.0 / df["pe"].replace(0, np.nan)
    pe_n = _minmax(inv_pe)

    return 0.5 * vol_n + 0.3 * rsi_n + 0.2 * pe_n


def apply_filters(
    df: pd.DataFrame,
    pe_max: float = 20.0,
    vol_mult: float = 2.0,
    rsi_min: float = 50.0,
) -> pd.DataFrame:
    """Apply the three filters as AND. Drops rows missing any required metric."""
    if df.empty:
        return df

    required = ["pe", "volume_ratio", "rsi", "current_price"]
    df = df.dropna(subset=required).copy()

    mask = (
        (df["pe"] < pe_max)
        & (df["volume_ratio"] > vol_mult)
        & (df["rsi"] > rsi_min)
    )
    return df[mask].copy()


def run_screen(
    market: str = "NSE",
    pe_max: float = 20.0,
    vol_mult: float = 2.0,
    rsi_min: float = 50.0,
    progress_callback=None,
) -> pd.DataFrame:
    """End-to-end: load universe, scan, filter, rank.

    Returns a DataFrame sorted by composite score descending, ready for display.
    """
    tickers = get_universe(market)
    raw = scan_universe(tickers, progress_callback=progress_callback)

    filtered = apply_filters(raw, pe_max=pe_max, vol_mult=vol_mult, rsi_min=rsi_min)
    if filtered.empty:
        return filtered.assign(score=pd.Series(dtype=float))

    filtered["score"] = compute_score(filtered)
    filtered = filtered.sort_values("score", ascending=False).reset_index(drop=True)
    return filtered


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--market", default="NSE", choices=["NSE", "NYSE"])
    p.add_argument("--pe", type=float, default=20.0)
    p.add_argument("--vol", type=float, default=2.0)
    p.add_argument("--rsi", type=float, default=50.0)
    args = p.parse_args()

    def cb(done, total, phase):
        print(f"  [{phase}] {done}/{total}")

    df = run_screen(args.market, args.pe, args.vol, args.rsi, progress_callback=cb)
    if df.empty:
        print("No matches.")
    else:
        print(df[["ticker", "current_price", "pe", "volume_ratio", "rsi", "score"]].head(20).to_string(index=False))
