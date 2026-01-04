from __future__ import annotations

import pandas as pd


def shift_daily_condition_to_next_trading_day(daily_cond: pd.Series) -> pd.Series:
    """Shift daily condition forward so that day i's condition becomes effective on the next daily bar date.

    This enforces: intraday on day D uses daily info up to day D-1 only.

    Returns a Series indexed by daily dates (python date) that represents the condition effective on that date.
    """
    if not isinstance(daily_cond.index, pd.DatetimeIndex):
        raise TypeError("daily_cond must have DatetimeIndex")

    idx = daily_cond.index
    dates = pd.Index([ts.date() for ts in idx])

    # Map each day's condition to the next available daily date
    mapping = {}
    for i in range(len(dates) - 1):
        mapping[dates[i + 1]] = bool(daily_cond.iloc[i])

    # First date has no prior day info
    out = pd.Series(mapping)
    out.index.name = "date"
    out.name = daily_cond.name or "daily_cond_effective"
    return out


def align_daily_to_intraday(daily_effective_by_date: pd.Series, intraday_index: pd.DatetimeIndex) -> pd.Series:
    """Align a per-date daily-effective series onto intraday timestamps by date."""
    intraday_dates = pd.Index([ts.date() for ts in intraday_index])
    aligned = pd.Series(intraday_dates, index=intraday_index, name="date").map(daily_effective_by_date)
    aligned = aligned.fillna(False).astype(bool)
    aligned.name = daily_effective_by_date.name or "daily_aligned"
    return aligned
