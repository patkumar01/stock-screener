"""Streamlit UI for the stock screener — Pretty Edition.

Run with:
    streamlit run app.py

Default port: 8501.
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
    "pe_max": 20.0,
    "vol_mult": 2.0,
    "rsi_min": 50.0,
    "top_n": 20,
    "refresh_secs": 30,
    "cache_ttl": 120,
}

MARKET_MAP = {
    "🇮🇳 NSE (Nifty 500)": "NSE",
    "🇺🇸 NYSE (S&P 500)": "NYSE",
}

CURRENCY_MAP = {"NSE": "₹", "NYSE": "$"}

# ---- Page config ----
st.set_page_config(
    page_title="Stock Screener Pro",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---- Custom CSS ----
st.markdown(
    """
    <style>
    /* Hide default Streamlit chrome */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Hero header */
    .hero {
        background: linear-gradient(135deg, #00C853 0%, #1976D2 100%);
        padding: 2rem 2rem 1.5rem 2rem;
        border-radius: 14px;
        margin-bottom: 1.5rem;
        color: white;
        box-shadow: 0 8px 24px rgba(0,0,0,0.25);
    }
    .hero h1 {
        margin: 0;
        font-size: 2.4rem;
        font-weight: 800;
        letter-spacing: -0.5px;
    }
    .hero p {
        margin: 0.4rem 0 0 0;
        font-size: 1.05rem;
        opacity: 0.95;
    }

    /* Filter chips row */
    .chips {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
        margin-bottom: 1rem;
    }
    .chip {
        background: #1A1F2C;
        border: 1px solid #2A3142;
        padding: 0.45rem 0.9rem;
        border-radius: 999px;
        font-size: 0.88rem;
        font-weight: 500;
        color: #C9D1D9;
    }
    .chip strong { color: #00E676; }

    /* KPI cards */
    .kpi-card {
        background: linear-gradient(160deg, #1A1F2C 0%, #141823 100%);
        border: 1px solid #2A3142;
        padding: 1.1rem 1.3rem;
        border-radius: 12px;
        height: 100%;
    }
    .kpi-label {
        font-size: 0.78rem;
        color: #8B949E;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        margin-bottom: 0.3rem;
    }
    .kpi-value {
        font-size: 1.9rem;
        font-weight: 700;
        color: #FFFFFF;
        line-height: 1.1;
    }
    .kpi-sub {
        font-size: 0.82rem;
        color: #6E7681;
        margin-top: 0.25rem;
    }

    /* Top pick card */
    .top-pick {
        background: linear-gradient(135deg, rgba(0,200,83,0.15) 0%, rgba(25,118,210,0.15) 100%);
        border: 1px solid rgba(0,200,83,0.4);
        padding: 1.4rem 1.6rem;
        border-radius: 14px;
        margin: 1rem 0 1.5rem 0;
    }
    .top-pick .label {
        font-size: 0.78rem;
        color: #00E676;
        text-transform: uppercase;
        letter-spacing: 1px;
        font-weight: 600;
        margin-bottom: 0.4rem;
    }
    .top-pick .ticker {
        font-size: 2.4rem;
        font-weight: 800;
        color: #FFFFFF;
        margin: 0;
    }
    .top-pick .stats {
        display: flex;
        gap: 1.6rem;
        margin-top: 0.7rem;
        flex-wrap: wrap;
    }
    .top-pick .stat-label {
        font-size: 0.72rem;
        color: #8B949E;
        text-transform: uppercase;
    }
    .top-pick .stat-value {
        font-size: 1.15rem;
        font-weight: 600;
        color: #FFFFFF;
    }

    /* Section headers */
    .section-title {
        font-size: 1.15rem;
        font-weight: 700;
        color: #FFFFFF;
        margin: 1.3rem 0 0.6rem 0;
        padding-bottom: 0.4rem;
        border-bottom: 1px solid #2A3142;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: #0B0F17;
    }
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #FFFFFF;
    }

    /* Empty state */
    .empty-state {
        text-align: center;
        padding: 3rem 1rem;
        background: #1A1F2C;
        border-radius: 12px;
        border: 1px dashed #2A3142;
    }
    .empty-state .icon { font-size: 3rem; margin-bottom: 0.5rem; }
    .empty-state h3 { color: #FFFFFF; margin: 0.3rem 0; }
    .empty-state p { color: #8B949E; margin: 0; }

    /* Dataframe tweaks */
    [data-testid="stDataFrame"] {
        border-radius: 10px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---- Cached scan ----
@st.cache_data(ttl=DEFAULTS["cache_ttl"], show_spinner=False)
def cached_scan(market_key: str) -> pd.DataFrame:
    tickers = get_universe(market_key)
    progress_text = st.empty()
    progress_bar = st.progress(0.0)

    def cb(done, total, phase):
        pct = done / max(total, 1)
        progress_bar.progress(min(pct, 1.0))
        phase_label = {"history": "📊 Fetching prices", "pe": "💰 Fetching P/E ratios"}.get(phase, phase)
        progress_text.markdown(f"**{phase_label}** — {done}/{total} tickers")

    df = scan_universe(tickers, progress_callback=cb)
    progress_bar.empty()
    progress_text.empty()
    return df


# ============== SIDEBAR ==============
with st.sidebar:
    st.markdown("## ⚙️ Controls")

    st.markdown("### 🌍 Market")
    market_label = st.selectbox(
        "Pick a market",
        options=list(MARKET_MAP.keys()),
        index=0,
        label_visibility="collapsed",
    )
    market_key = MARKET_MAP[market_label]

    st.markdown("### 🎯 Filters")
    pe_max = st.slider("P/E ratio below", 5.0, 50.0, DEFAULTS["pe_max"], 0.5)
    vol_mult = st.slider("Volume spike (× 20-day avg)", 1.0, 10.0, DEFAULTS["vol_mult"], 0.1)
    rsi_min = st.slider("RSI(14) above", 30.0, 80.0, DEFAULTS["rsi_min"], 1.0)

    st.markdown("### 📋 Display")
    top_n = st.slider("Show top N", 5, 50, DEFAULTS["top_n"], 5)

    st.markdown("### ⏱️ Refresh")
    refresh_secs = st.slider("Auto-refresh (sec)", 15, 300, DEFAULTS["refresh_secs"], 5)
    auto_refresh = st.toggle("Auto-refresh enabled", value=True)
    if st.button("🔄 Force re-scan", use_container_width=True):
        cached_scan.clear()
        st.rerun()

    st.markdown("---")
    st.caption("📡 Data: Yahoo Finance via yfinance")
    st.caption("⚠️ Not investment advice")


# ============== HERO HEADER ==============
st.markdown(
    f"""
    <div class="hero">
        <h1>📈 Stock Screener Pro</h1>
        <p>Find bullish breakouts in {market_label.split(' ', 1)[1]} — filtered by value, volume, and momentum.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Filter chips
st.markdown(
    f"""
    <div class="chips">
        <div class="chip">📉 P/E &lt; <strong>{pe_max:g}</strong></div>
        <div class="chip">📊 Volume &gt; <strong>{vol_mult:g}×</strong> 20-day avg</div>
        <div class="chip">🚀 RSI(14) &gt; <strong>{rsi_min:g}</strong></div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============== DATA SCAN ==============
with st.spinner(f"Loading {market_label}…"):
    raw_df = cached_scan(market_key)

filtered = apply_filters(raw_df, pe_max=pe_max, vol_mult=vol_mult, rsi_min=rsi_min)
if not filtered.empty:
    filtered = filtered.copy()
    filtered["score"] = compute_score(filtered)
    filtered = filtered.sort_values("score", ascending=False).reset_index(drop=True)

now_str = datetime.now().strftime("%H:%M:%S")
currency = CURRENCY_MAP.get(market_key, "")


# ============== KPI CARDS ==============
c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">📦 Universe</div>
            <div class="kpi-value">{len(raw_df):,}</div>
            <div class="kpi-sub">stocks scanned</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c2:
    match_color = "#00E676" if len(filtered) > 0 else "#F44336"
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">✅ Matches</div>
            <div class="kpi-value" style="color: {match_color};">{len(filtered)}</div>
            <div class="kpi-sub">passed all filters</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c3:
    if not filtered.empty:
        avg_rsi = filtered["rsi"].mean()
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">📈 Avg RSI</div>
                <div class="kpi-value">{avg_rsi:.1f}</div>
                <div class="kpi-sub">across matches</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">📈 Avg RSI</div>
                <div class="kpi-value">—</div>
                <div class="kpi-sub">no matches</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

with c4:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">🕐 Last Update</div>
            <div class="kpi-value" style="font-size: 1.5rem;">{now_str}</div>
            <div class="kpi-sub">refreshes every {refresh_secs}s</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ============== TOP PICK HIGHLIGHT ==============
if not filtered.empty:
    top = filtered.iloc[0]
    st.markdown(
        f"""
        <div class="top-pick">
            <div class="label">🏆 Top Pick</div>
            <p class="ticker">{top['ticker']}</p>
            <div class="stats">
                <div>
                    <div class="stat-label">Price</div>
                    <div class="stat-value">{currency}{top['current_price']:,.2f}</div>
                </div>
                <div>
                    <div class="stat-label">P/E</div>
                    <div class="stat-value">{top['pe']:.2f}</div>
                </div>
                <div>
                    <div class="stat-label">Volume</div>
                    <div class="stat-value">{top['volume_ratio']:.2f}×</div>
                </div>
                <div>
                    <div class="stat-label">RSI</div>
                    <div class="stat-value">{top['rsi']:.1f}</div>
                </div>
                <div>
                    <div class="stat-label">Score</div>
                    <div class="stat-value">{top['score']:.3f}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ============== RESULTS ==============
if filtered.empty:
    st.markdown(
        """
        <div class="empty-state">
            <div class="icon">🔍</div>
            <h3>No matches right now</h3>
            <p>Try loosening the filters in the sidebar — lower the P/E ceiling or RSI threshold.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    # ----- Top picks bar chart -----
    st.markdown('<div class="section-title">🏅 Top picks by composite score</div>', unsafe_allow_html=True)
    chart_df = filtered.head(min(10, len(filtered)))[["ticker", "score"]].set_index("ticker")
    st.bar_chart(chart_df, height=280, color="#00C853")

    # ----- Ranked table -----
    st.markdown('<div class="section-title">📋 Ranked results</div>', unsafe_allow_html=True)

    display = filtered.head(top_n).copy()
    display.insert(0, "Rank", [f"#{i}" for i in range(1, len(display) + 1)])
    display = display.rename(
        columns={
            "ticker": "Ticker",
            "current_price": f"Price ({currency})",
            "pe": "P/E",
            "volume_ratio": "Vol Ratio",
            "rsi": "RSI(14)",
            "score": "Score",
        }
    )[["Rank", "Ticker", f"Price ({currency})", "P/E", "Vol Ratio", "RSI(14)", "Score"]]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        column_config={
            f"Price ({currency})": st.column_config.NumberColumn(format="%.2f"),
            "P/E": st.column_config.NumberColumn(format="%.2f", help="Lower = cheaper valuation"),
            "Vol Ratio": st.column_config.NumberColumn(format="%.2fx", help="Today's volume vs 20-day avg"),
            "RSI(14)": st.column_config.ProgressColumn(
                format="%.1f", min_value=0, max_value=100, help="Momentum: 50+ is bullish, 70+ overbought"
            ),
            "Score": st.column_config.ProgressColumn(
                format="%.3f", min_value=0.0, max_value=1.0, help="Higher = better"
            ),
        },
        height=min(700, 50 + 35 * len(display)),
    )

    # ----- Raw scan -----
    with st.expander("🔬 See full scan output (all stocks, including filtered out)"):
        st.dataframe(raw_df, use_container_width=True, hide_index=True)


# ============== AUTO REFRESH ==============
if auto_refresh:
    time.sleep(refresh_secs)
    st.rerun()
