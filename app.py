"""Streamlit UI for the stock screener.

Run with:
    streamlit run app.py

Default port: 8501. Override with `streamlit run app.py --server.port 8502`.
"""
from __future__ import annotations

import time
from datetime import datetime

import pandas as pd
import streamlit as st

from screener import apply_filters, compute_score
from data_fetcher import scan_universe
from universes import get_universe

# ---- Defaults ----
DEFAULTS = {
    "market": "NSE (Nifty 500)",
    "pe_max": 20.0,
    "vol_mult": 2.0,
    "rsi_min": 50.0,
    "top_n": 20,
    "refresh_secs": 30,
    "cache_ttl": 120,  # seconds — how long a scan result is reused
}

MARKET_MAP = {
    "NSE (Nifty 500)": "NSE",
    "NYSE (S&P 500)": "NYSE",
}

# ---- Page config ----
st.set_page_config(
    page_title="Stock Screener — P/E + Volume + RSI",
    page_icon="📈",
    layout="wide",
)


# ---- Cached scan ----
@st.cache_data(ttl=DEFAULTS["cache_ttl"], show_spinner=False)
def cached_scan(market_key: str) -> pd.DataFrame:
    """Cached universe scan. TTL ensures we re-fetch every couple of minutes."""
    tickers = get_universe(market_key)
    progress_text = st.empty()
    progress_bar = st.progress(0.0)

    def cb(done, total, phase):
        pct = done / max(total, 1)
        progress_bar.progress(min(pct, 1.0))
        progress_text.text(f"Scanning {market_key} — {phase}: {done}/{total}")

    df = scan_universe(tickers, progress_callback=cb)
    progress_bar.empty()
    progress_text.empty()
    return df


# ---- Sidebar controls ----
st.sidebar.title("⚙️ Filters")

market_label = st.sidebar.selectbox(
    "Market",
    options=list(MARKET_MAP.keys()),
    index=0,
    help="Switching markets triggers a fresh scan.",
)
market_key = MARKET_MAP[market_label]

st.sidebar.markdown("---")
st.sidebar.markdown("**Screening criteria**")

pe_max = st.sidebar.slider(
    "P/E ratio below",
    min_value=5.0,
    max_value=50.0,
    value=DEFAULTS["pe_max"],
    step=0.5,
)
vol_mult = st.sidebar.slider(
    "Volume spike (× 20-day avg)",
    min_value=1.0,
    max_value=10.0,
    value=DEFAULTS["vol_mult"],
    step=0.1,
)
rsi_min = st.sidebar.slider(
    "RSI(14) above",
    min_value=30.0,
    max_value=80.0,
    value=DEFAULTS["rsi_min"],
    step=1.0,
)
top_n = st.sidebar.slider(
    "Show top N",
    min_value=5,
    max_value=50,
    value=DEFAULTS["top_n"],
    step=5,
)

st.sidebar.markdown("---")
st.sidebar.markdown("**Refresh**")
refresh_secs = st.sidebar.slider(
    "Auto-refresh (seconds)",
    min_value=15,
    max_value=300,
    value=DEFAULTS["refresh_secs"],
    step=5,
    help="UI re-renders this often. Underlying data is cached for ~2 min to respect Yahoo limits.",
)
auto_refresh = st.sidebar.toggle("Auto-refresh", value=True)
if st.sidebar.button("🔄 Force re-scan"):
    cached_scan.clear()
    st.rerun()

# ---- Main panel ----
st.title("📈 Stock Screener")
st.caption(
    "Filters: **P/E < {pe} • Volume > {vol}× 20-day avg • RSI(14) > {rsi}**".format(
        pe=pe_max, vol=vol_mult, rsi=rsi_min
    )
)

# Status row
status_col1, status_col2, status_col3 = st.columns(3)

with st.spinner(f"Loading {market_label}…"):
    raw_df = cached_scan(market_key)

filtered = apply_filters(raw_df, pe_max=pe_max, vol_mult=vol_mult, rsi_min=rsi_min)
if not filtered.empty:
    filtered = filtered.copy()
    filtered["score"] = compute_score(filtered)
    filtered = filtered.sort_values("score", ascending=False).reset_index(drop=True)

now_str = datetime.now().strftime("%H:%M:%S")
status_col1.metric("Universe size", f"{len(raw_df)}")
status_col2.metric("Matches", f"{len(filtered)}")
status_col3.metric("Last update", now_str)

st.markdown("---")

# Results table
if filtered.empty:
    st.info("No stocks match all three filters right now. Try loosening the thresholds in the sidebar.")
else:
    display = filtered.head(top_n).copy()
    display.insert(0, "Rank", range(1, len(display) + 1))
    display = display.rename(
        columns={
            "ticker": "Ticker",
            "current_price": "Price",
            "pe": "P/E",
            "volume_ratio": "Vol Ratio",
            "rsi": "RSI(14)",
            "score": "Score",
        }
    )[["Rank", "Ticker", "Price", "P/E", "Vol Ratio", "RSI(14)", "Score"]]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Price": st.column_config.NumberColumn(format="%.2f"),
            "P/E": st.column_config.NumberColumn(format="%.2f"),
            "Vol Ratio": st.column_config.NumberColumn(format="%.2fx"),
            "RSI(14)": st.column_config.NumberColumn(format="%.1f"),
            "Score": st.column_config.ProgressColumn(
                format="%.3f", min_value=0.0, max_value=1.0
            ),
        },
        height=min(600, 50 + 35 * len(display)),
    )

    with st.expander("📊 Raw scan output (all tickers, including those filtered out)"):
        st.dataframe(raw_df, use_container_width=True, hide_index=True)

# Footer
st.markdown("---")
st.caption(
    "Data: Yahoo Finance via yfinance. Prices may be delayed 15+ minutes. "
    "Scoring: 0.5×Volume + 0.3×RSI + 0.2×(1/PE), each min-max normalized within matches."
)

# ---- Auto-refresh ----
if auto_refresh:
    time.sleep(refresh_secs)
    st.rerun()
