# Backtesting Skeleton (ES example)

This is a minimal, modular backtesting codebase designed for:
- Standardized OHLCV input across instruments/timeframes
- Modular, vectorized condition generation
- Stateful trade simulation (stop/target)
- A thin runner layer (manual split / walk-forward ready)

## Project layout
- `data/` : local data folder (ignored by git)
- `src/bt/` : core library
- `scripts/` : runnable entry points
- `outputs/` : generated results (ignored by git)

## Data expectations
- CSV files from Databento with timestamp column `ts_event` in UTC, plus `open,high,low,close,volume`.
- This code reads only those columns.

Example filenames (current loader supports these patterns):
- `ES_ohlcv-1d_v0_all.csv`
- `ES_ohlcv-1h_v0_all.csv`
- `ES_ohlcv-1m_v0_2021.csv` (year-partitioned for 1m is supported)

Put your files under:
- `C:\repo\backtesting\data\` (Windows)

## Quickstart (Windows / PyCharm)
1) Create venv, install deps:
   ```bash
   pip install -r requirements.txt
   ```
2) 3) Run:
   ```bash
   python scripts\run_es_example_2021.py --data-dir C:\repo\backtesting\data
   ```

Output will be written to:
- `outputs/es_example_2021/trades.csv`

## Notes
- Daily condition is **shifted forward** so that intraday on day D uses daily info from day D-1 (no same-day daily lookahead).
- Entry is at **next bar open** (default). You can switch to signal close via config.


## Config-driven runs
Run the example using a JSON config:
```bash
python scripts\run_from_config.py --config configs\es_example_2021.json --data-dir C:\repo\backtesting\data
```
You can edit `configs/es_example_2021.json` to change conditions, thresholds, and execution rules.


### Running (no CLI args)
Edit `configs/run.json`, then run from repo root:
```bash
python main.py
```
Or:
```bash
python scripts\\run.py
```


## Multiple years
In `configs/run.json`, replace:
```json
"year": 2025
```
with one of:
```json
"years": [2021, 2022, 2023]
```
or:
```json
"years": {"start": 2021, "end": 2025}
```

## Extension window for triggers
Per condition:
- `"edge": "rising"` triggers only on the first True after False (e.g., first RSI<30 bar)
- `"extend_bars": 5` keeps that condition True for 5 more candles.

## Trade charts
Each run saves PNGs under:
`outputs/<symbol>_<year>_<tf>/trade_charts/`


## Notes
### Years config
Use either:
- `"years": [2024, 2025]` (recommended)
- or `"years": {"start": 2021, "end": 2025}`
For convenience, `"year": [2024, 2025]` is also accepted.

### Trade chart export (Plotly)
PNG export uses Plotly's image engine. Install:
```bash
pip install -U kaleido
```


## Output layout (aggregated years)
All requested years are written into ONE run folder:
`outputs/<symbol>_<startYear>-<endYear>_<tf>/`
Files:
- trades.csv
- stats.json
- equity_curve.csv
- equity_curve.png
- signals_debug.csv
- trade_charts/*.png

## Kaleido logs
Kaleido/Choreographer INFO logs are suppressed in `bt.utils.logging.setup_logging()`.


## Disable per-trade charts
Set in `configs/run.json`:
```json
"save_charts": false
```

## Cooldown: skip next entry after an exit
Set in `execution`:
```json
"skip_next_entry_after_exit": true
```

An additional example config is provided: `configs/es_example_daily_breakout_2024_2025.json`.
