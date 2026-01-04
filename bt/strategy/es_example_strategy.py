from __future__ import annotations

from dataclasses import dataclass
import pandas as pd

from bt.conditions.daily_ema_condition import daily_above_ema_n_days
from bt.conditions.rsi_oversold import rsi_oversold
from bt.conditions.one_min_breakout import new_high_close_above_prev_high
from bt.strategy.align import shift_daily_condition_to_next_trading_day, align_daily_to_intraday


@dataclass(frozen=True)
class ESExampleStrategyConfig:
    ema_span: int = 5
    ema_days: int = 3

    rsi_period: int = 14
    rsi_threshold: float = 30.0


def build_entry_signal(
    bars_1d: pd.DataFrame,
    bars_1m: pd.DataFrame,
    cfg: ESExampleStrategyConfig,
) -> pd.Series:
    """Return a boolean Series indexed by 1m timestamps where entry is allowed."""

    # 1) Daily condition (computed on daily bars, then shifted to next trading day and aligned to intraday)
    daily_cond = daily_above_ema_n_days(
        bars_1d,
        params={"ema_span": cfg.ema_span, "n_days": cfg.ema_days},
    )
    daily_effective = shift_daily_condition_to_next_trading_day(daily_cond)
    daily_on_1m = align_daily_to_intraday(daily_effective, bars_1m.index)

    # 2) RSI oversold on 1m
    rsi_cond = rsi_oversold(
        bars_1m,
        params={"period": cfg.rsi_period, "threshold": cfg.rsi_threshold},
    )

    # 3) New high + close above prev high on 1m
    breakout_cond = new_high_close_above_prev_high(bars_1m, params={})

    entry = daily_on_1m & rsi_cond & breakout_cond
    entry.name = "entry_signal"
    return entry
