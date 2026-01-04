from __future__ import annotations
import pandas as pd

def new_high_close_above_prev_high(bars: pd.DataFrame, params: dict) -> pd.Series:
    """1m breakout: current bar makes new high and closes above previous bar's high."""
    prev_high = bars["high"].shift(1)
    cond = (bars["high"] > prev_high) & (bars["close"] > prev_high)
    cond = cond.fillna(False).astype(bool)
    return cond
