from __future__ import annotations
import pandas as pd

def ema(series: pd.Series, span: int) -> pd.Series:
    """Exponential moving average (span-based, adjust=False)."""
    return series.ewm(span=span, adjust=False).mean()
