from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Optional

import pandas as pd


@dataclass(frozen=True)
class ConditionSpec:
    name: str
    timeframe: str
    func: Callable[[pd.DataFrame, Dict], pd.Series]
    params: Dict


def ensure_bool_series(series: pd.Series, name: str) -> pd.Series:
    if not isinstance(series, pd.Series):
        raise TypeError(f"Condition {name} did not return a pandas Series")
    if series.dtype != bool:
        series = series.astype(bool)
    return series
