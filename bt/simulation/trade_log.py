from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional
import pandas as pd


@dataclass
class Trade:
    trade_id: int
    symbol: str
    direction: str  # "LONG"
    qty: int

    entry_ts: pd.Timestamp
    entry_price: float

    stop_price: float
    target_price: float

    exit_ts: pd.Timestamp
    exit_price: float
    exit_reason: str  # STOP / TARGET / ...

    pnl_points: float
    pnl_dollars: float

    def to_dict(self) -> dict:
        d = asdict(self)
        # Ensure timestamps serialize nicely
        d["entry_ts"] = str(self.entry_ts)
        d["exit_ts"] = str(self.exit_ts)
        return d
