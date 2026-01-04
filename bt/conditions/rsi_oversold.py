from __future__ import annotations
import pandas as pd

from bt.indicators.rsi import rsi

def rsi_oversold(bars: pd.DataFrame, params: dict) -> pd.Series:
    period = int(params.get("period", 14))
    threshold = float(params.get("threshold", 30.0))
    rsi_line = rsi(bars["close"], period=period)
    cond = rsi_line < threshold
    cond = cond.fillna(False).astype(bool)
    return cond
