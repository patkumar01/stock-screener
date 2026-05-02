"""Technical indicators: RSI(14) with Wilder smoothing, 20-day avg volume."""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_rsi(close: pd.Series, period: int = 14) -> float:
    """Compute the most recent RSI value using Wilder's smoothing.

    Returns np.nan if there is insufficient data.
    """
    if close is None or len(close) < period + 1:
        return float("nan")

    delta = close.diff().dropna()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    # Wilder's smoothing: first value = simple average of first `period` values,
    # subsequent values = ((prev * (period-1)) + current) / period
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    val = rsi.iloc[-1]
    return float(val) if pd.notna(val) else float("nan")


def compute_volume_ratio(volume: pd.Series, window: int = 20) -> float:
    """Latest volume divided by the 20-day average (excluding today).

    Returns np.nan if insufficient data or if average volume is zero.
    """
    if volume is None or len(volume) < window + 1:
        return float("nan")

    latest = float(volume.iloc[-1])
    avg = float(volume.iloc[-(window + 1):-1].mean())
    if avg <= 0 or pd.isna(avg):
        return float("nan")
    return latest / avg


def compute_indicators_for_ticker(hist: pd.DataFrame) -> dict:
    """Given a yfinance history DataFrame (columns: Open, High, Low, Close, Volume),
    return a dict with current_price, rsi, volume_ratio, latest_volume.
    """
    if hist is None or hist.empty or "Close" not in hist.columns:
        return {
            "current_price": float("nan"),
            "rsi": float("nan"),
            "volume_ratio": float("nan"),
            "latest_volume": float("nan"),
        }

    close = hist["Close"].dropna()
    volume = hist["Volume"].dropna() if "Volume" in hist.columns else pd.Series(dtype=float)

    return {
        "current_price": float(close.iloc[-1]) if len(close) else float("nan"),
        "rsi": compute_rsi(close, period=14),
        "volume_ratio": compute_volume_ratio(volume, window=20),
        "latest_volume": float(volume.iloc[-1]) if len(volume) else float("nan"),
    }
