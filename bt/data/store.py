from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Sequence

import numpy as np
import pandas as pd

from bt.data.schemas import OHLCV_COLS

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class DataRequest:
    symbol: str           # e.g., "ES"
    timeframe: str        # "1d", "1h", "1m"
    start: pd.Timestamp   # inclusive
    end: pd.Timestamp     # inclusive


class BarStore:
    """Loads Databento OHLCV CSVs from a directory and normalizes to a common schema."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)

    def _glob_files(self, symbol: str, timeframe: str) -> list[Path]:
        # Supports:
        # - ES_ohlcv-1d_v0_all.csv
        # - ES_ohlcv-1h_v0_all.csv
        # - ES_ohlcv-1m_v0_2021.csv (year-partitioned)
        pattern = f"{symbol}_ohlcv-{timeframe}_v0_*.csv"
        files = sorted(self.data_dir.glob(pattern))
        return files

    @staticmethod
    def _year_from_filename(path: Path) -> Optional[int]:
        m = re.search(r"_v0_(\d{4})\.csv$", path.name)
        if not m:
            return None
        return int(m.group(1))

    def _select_files_for_range(self, files: Sequence[Path], start: pd.Timestamp, end: pd.Timestamp) -> list[Path]:
        # If files are partitioned by year (common for 1m), select only relevant years.
        years = set(range(start.year, end.year + 1))
        selected: list[Path] = []
        for f in files:
            y = self._year_from_filename(f)
            if y is None:
                selected.append(f)  # includes *_all.csv
            elif y in years:
                selected.append(f)
        return selected

    def load(self, req: DataRequest) -> pd.DataFrame:
        if req.start.tz is None or req.end.tz is None:
            raise ValueError("start/end must be tz-aware (UTC recommended)")
        if req.end < req.start:
            raise ValueError("end must be >= start")

        files = self._glob_files(req.symbol, req.timeframe)
        if not files:
            raise FileNotFoundError(f"No files found for {req.symbol} {req.timeframe} under {self.data_dir}")

        files = self._select_files_for_range(files, req.start, req.end)
        if not files:
            raise FileNotFoundError(f"No files in range for {req.symbol} {req.timeframe} under {self.data_dir}")

        dfs: list[pd.DataFrame] = []
        usecols = ["ts_event", *OHLCV_COLS]

        for f in files:
            _LOGGER.info("Loading %s", f.name)
            df = pd.read_csv(
                f,
                usecols=usecols,
                parse_dates=["ts_event"],
            )
            dfs.append(df)

        out = pd.concat(dfs, ignore_index=True)

        # Normalize
        out = out.rename(columns={"ts_event": "ts"})
        out["ts"] = pd.to_datetime(out["ts"], utc=True)
        out = out.sort_values("ts").drop_duplicates(subset=["ts"], keep="last")
        out = out.set_index("ts")

        # Enforce float
        for c in OHLCV_COLS:
            out[c] = out[c].astype(float)

        # Validate OHLC
        bad = (out["high"] < out[["open", "close"]].max(axis=1)) | (out["low"] > out[["open", "close"]].min(axis=1))
        if bad.any():
            n = int(bad.sum())
            _LOGGER.warning("Found %d bars with invalid OHLC relationships. Keeping them but you should inspect.", n)

        # Clip to range
        out = out.loc[(out.index >= req.start) & (out.index <= req.end)]
        return out
