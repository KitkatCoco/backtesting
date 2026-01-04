from __future__ import annotations
from dataclasses import dataclass
import pandas as pd

@dataclass(frozen=True)
class DateRange:
    start: pd.Timestamp
    end: pd.Timestamp  # inclusive

    @staticmethod
    def from_year(year: int, tz: str = "UTC") -> "DateRange":
        start = pd.Timestamp(f"{year}-01-01", tz=tz)
        end = pd.Timestamp(f"{year}-12-31 23:59:59", tz=tz)
        return DateRange(start=start, end=end)
