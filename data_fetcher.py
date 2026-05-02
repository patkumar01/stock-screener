# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with this repository.

## Project Overview

A near real-time stock screener that scans Indian (Nifty 500) or US (S&P 500) equities and surfaces stocks meeting all three of the following technical/fundamental conditions:

1. **P/E ratio < 20** (trailing twelve months)
2. **Volume spike > 2x** the 20-day average volume
3. **RSI(14) > 50** (bullish momentum)

Results are ranked by a composite score and displayed in a Streamlit dashboard.

## Architecture

```
stock-screener/
├── CLAUDE.md              # This file
├── README.md              # User-facing instructions
├── requirements.txt       # Python dependencies
├── app.py                 # Streamlit UI entry point
├── screener.py            # Core screening logic (filters + ranking)
├── data_fetcher.py        # yfinance wrappers, caching, rate-limit-safe batching
├── indicators.py          # Technical indicators (RSI, volume ratio)
├── universes.py           # Loads Nifty 500 / S&P 500 ticker lists
├── data/
│   ├── nifty500.csv       # Bundled Nifty 500 tickers (.NS suffix)
│   └── sp500.csv          # S&P 500 tickers (auto-fetched from Wikipedia, cached)
└── .streamlit/
    └── config.toml        # Streamlit theme/server config
```

### Component responsibilities

- **`universes.py`** — Returns list of yfinance-compatible tickers for the selected market. Nifty 500 from bundled CSV; S&P 500 fetched from Wikipedia on first run, cached to `data/sp500.csv`.
- **`data_fetcher.py`** — Batched yfinance calls with retry/backoff. Uses `st.cache_data` with a configurable TTL. Returns a dict per ticker: `{price, pe, volume, avg_volume_20d, rsi_14}`.
- **`indicators.py`** — Computes RSI(14) using Wilder's smoothing and 20-day average volume from historical OHLCV.
- **`screener.py`** — Applies the three filters as AND, computes composite ranking score, returns sorted DataFrame.
- **`app.py`** — Streamlit UI: market selector, filter controls (with sensible defaults), auto-refresh loop, ranked results table, scan progress indicator.

### Data flow

```
User selects market (NSE/NYSE)
  → universes.py loads tickers
  → data_fetcher.py batches yfinance calls (cached)
  → indicators.py computes RSI + volume ratio per ticker
  → screener.py filters (P/E<20 AND VolRatio>2 AND RSI>50) and ranks
  → app.py renders table, auto-refreshes every 30s
```

## Running the App

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app runs on **http://localhost:8501** by default.

## Key Design Decisions

### Refresh strategy
yfinance scanning ~500 tickers takes 2–5 minutes — far longer than the 30s refresh cadence requested. The app uses a **rolling cache** (`st.cache_data` with 120s TTL per ticker batch) so the UI re-renders every 30s with the freshest available data, even if a full scan is mid-flight. A progress bar shows scan status.

### Composite ranking score
Each filter passes a binary gate, then survivors are ranked by:

```
score = 0.5 * normalize(volume_ratio) + 0.3 * normalize(rsi) + 0.2 * normalize(1/pe)
```

Normalization is min-max within the filtered set. Higher volume spike and stronger momentum dominate; cheap valuation is a tie-breaker.

### RSI implementation
Standard Wilder's smoothing with 14-period lookback, computed from 60 daily candles to ensure the smoothing has stabilized.

### Tickers without P/E
Stocks lacking a trailing P/E (loss-making, REITs, recent IPOs) are excluded from the screen rather than treated as "passing" the P/E filter.

### Rate limiting
yfinance has no official rate limit but Yahoo will throttle aggressive scrapers. Mitigations:
- Batch downloads via `yf.download(tickers, ...)` (one HTTP call for many tickers' price history)
- Per-ticker `info` calls (needed for P/E) are throttled with a small sleep and chunked
- Failed tickers are skipped silently and retried on next cycle

## Common Development Tasks

### Add a new universe
1. Add ticker CSV to `data/`
2. Add a loader function in `universes.py`
3. Add the option to the `market` selectbox in `app.py`

### Adjust filter thresholds
All thresholds are exposed as Streamlit sidebar controls in `app.py`. Defaults live in a `DEFAULTS` dict at the top of that file.

### Change the ranking formula
Edit `compute_score()` in `screener.py`. Weights and the included factors are isolated there.

### Refresh ticker lists
- **Nifty 500:** Replace `data/nifty500.csv`. The format is one ticker per line in column `Symbol`, with `.NS` suffix already applied (e.g., `RELIANCE.NS`).
- **S&P 500:** Delete `data/sp500.csv` — it will be re-fetched from Wikipedia on next launch.

## Known Limitations

- **Markets-closed data:** When NSE or NYSE is closed, "current price" is the last close. The app does not distinguish live vs. delayed prices.
- **`.info` reliability:** yfinance's `info` endpoint can be flaky — some tickers occasionally return incomplete data and will be dropped from a given scan cycle.
- **No persistence:** The app is stateless. Scan history, alerts, and watchlists are out of scope for v1.
- **No authentication:** Bind to localhost only; do not expose to the public internet without a reverse proxy + auth.

## Dependencies

- `streamlit` — UI framework
- `yfinance` — Market data
- `pandas`, `numpy` — Data manipulation and indicators
- `requests`, `lxml` — Wikipedia scrape for S&P 500 list

## Testing

Manual testing during development. To dry-run the screener without the UI:

```python
from screener import run_screen
df = run_screen(market="NSE", pe_max=20, vol_mult=2.0, rsi_min=50)
print(df.head(20))
```
