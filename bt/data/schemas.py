from __future__ import annotations
from dataclasses import dataclass

OHLCV_COLS = ("open", "high", "low", "close", "volume")

@dataclass(frozen=True)
class Bars:
    """Normalized OHLCV bars.

    Index: tz-aware UTC timestamps.
    Columns: open/high/low/close/volume as float.
    """
    pass
