from __future__ import annotations

import pandas as pd


def first_close_above_prev_high(bars: pd.DataFrame, params: dict) -> pd.Series:
    """True on the first bar whose close is > previous bar's high.

    This is a daily-timeframe breakout trigger. Returns a boolean Series aligned to bars.index.
    """
    close = bars["close"]
    prev_high = bars["high"].shift(1)
    raw = (close > prev_high).fillna(False)

    # "first" close above prev high means rising edge of raw
    first = (raw & (~raw.shift(1).fillna(False))).astype(bool)
    first.name = "first_close_above_prev_high"
    return first
