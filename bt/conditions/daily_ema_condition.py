from __future__ import annotations
import pandas as pd

from bt.indicators.ema import ema

def daily_above_ema_n_days(bars: pd.DataFrame, params: dict) -> pd.Series:
    """True when close has been above EMA(span) for at least n consecutive days."""
    span = int(params.get("ema_span", 5))
    n_days = int(params.get("n_days", 3))

    close = bars["close"]
    ema_line = ema(close, span=span)
    above = close > ema_line

    # consecutive >= n_days, vectorized via rolling sum
    cond = above.rolling(window=n_days).sum() >= n_days
    cond = cond.fillna(False).astype(bool)
    return cond
