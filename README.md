# Stock Screener — P/E + Volume + RSI

A near real-time stock screener with a Streamlit dashboard. Scans the **Nifty 500 (NSE)** or **S&P 500 (NYSE)** and surfaces stocks meeting all three of:

1. **P/E ratio < 20**
2. **Volume > 2× 20-day average**
3. **RSI(14) > 50**

Results are ranked by a composite score and the top 20 are shown.

## Setup

Requires Python 3.9+.

```bash
cd stock-screener
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

The app will be available at **http://localhost:8501**.

To use a different port:

```bash
streamlit run app.py --server.port 8502
```

## How it works

- **Universe loading:** Nifty 500 from bundled CSV (`data/nifty500.csv`); S&P 500 fetched from Wikipedia on first run and cached to `data/sp500.csv`.
- **Data fetching:** Batched yfinance downloads for price history (50 tickers per HTTP call), concurrent P/E lookups (8 workers).
- **Indicators:** RSI(14) with Wilder's smoothing; volume ratio = today's volume ÷ 20-day average (excluding today).
- **Refresh:** UI auto-refreshes every 30 seconds (configurable). Underlying data is cached for ~2 minutes to respect Yahoo's rate limits.

## Sidebar controls

| Control | Default | Notes |
|---|---|---|
| Market | NSE (Nifty 500) | Switch between Indian and US markets. |
| P/E ratio below | 20.0 | Tighten or loosen the valuation filter. |
| Volume spike | 2.0× | Threshold over 20-day average. |
| RSI(14) above | 50.0 | Bullish momentum threshold. |
| Show top N | 20 | How many ranked results to display. |
| Auto-refresh | 30s | UI re-render cadence. |
| Force re-scan | — | Clear cache and refetch all data. |

## Project structure

```
stock-screener/
├── CLAUDE.md           # Engineering notes for Claude Code
├── README.md           # This file
├── requirements.txt
├── app.py              # Streamlit UI
├── screener.py         # Filter + ranking logic
├── data_fetcher.py     # yfinance wrappers
├── indicators.py       # RSI, volume ratio
├── universes.py        # Ticker list loaders
├── data/
│   ├── nifty500.csv
│   └── sp500.csv       # Auto-generated on first run
└── .streamlit/
    └── config.toml
```

## CLI dry-run

To run the screener without the UI (useful for debugging):

```bash
python screener.py --market NSE --pe 20 --vol 2.0 --rsi 50
python screener.py --market NYSE --pe 25 --vol 1.5 --rsi 55
```

## Known limitations

- **Markets-closed:** When NSE/NYSE is closed, "current price" is the last close.
- **P/E availability:** Loss-making stocks and REITs are excluded (no trailing P/E).
- **First scan is slow:** ~2–3 minutes for 500 tickers. Subsequent loads use the cache.
- **Localhost only:** Do not expose to the public internet without auth.

## Disclaimer

This tool is for educational and research purposes only. It is not investment advice. Data may be delayed or inaccurate.
