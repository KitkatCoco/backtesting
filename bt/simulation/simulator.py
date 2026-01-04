from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import pandas as pd

from bt.indicators.atr import atr
from bt.simulation.trade_log import Trade

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExecutionConfig:
    entry_at: str = "next_open"  # "next_open" (default) or "signal_close"
    qty: int = 100
    long_only: bool = True

    atr_period: int = 14
    atr_mult: float = 2.5
    rr: float = 2.0  # reward:risk

    skip_next_entry_after_exit: bool = False
    contract_multiplier: float = 50.0  # ES point value


@dataclass
class BacktestResult:
    trades: pd.DataFrame


def _check_exit_long(open_p: float, high: float, low: float, stop: float, target: float) -> tuple[Optional[float], Optional[str]]:
    """Return (exit_price, reason) or (None, None) if still in position."""
    # Gap checks first
    if open_p <= stop:
        return open_p, "STOP_GAP"
    if open_p >= target:
        return open_p, "TARGET_GAP"

    # Ambiguous within-bar hit: conservative -> stop first
    if low <= stop and high >= target:
        return stop, "STOP_BOTH"

    if low <= stop:
        return stop, "STOP"
    if high >= target:
        return target, "TARGET"
    return None, None


def run_long_only_bracket_strategy(
    symbol: str,
    bars_1m: pd.DataFrame,
    entry_signal: pd.Series,
    cfg: ExecutionConfig,
) -> BacktestResult:
    """Stateful simulator:
    - Evaluate entry_signal at bar close (vectorized, precomputed).
    - Enter long at NEXT bar open (default) or at signal bar close.
    - Stop = entry - atr_mult * ATR(signal_bar)
    - Target = entry + rr * risk
    - One position at a time.

    Notes:
    - For `entry_at="signal_close"`, the bracket becomes active starting the next bar (to avoid bar-path ambiguity).
    """

    if not isinstance(bars_1m.index, pd.DatetimeIndex):
        raise TypeError("bars_1m must be indexed by DatetimeIndex")
    if not entry_signal.index.equals(bars_1m.index):
        raise ValueError("entry_signal must share the exact same index as bars_1m")

    if cfg.entry_at not in {"next_open", "signal_close"}:
        raise ValueError("entry_at must be 'next_open' or 'signal_close'")

    # Precompute ATR on 1m bars
    atr_line = atr(bars_1m["high"], bars_1m["low"], bars_1m["close"], period=cfg.atr_period)
    atr_line = atr_line.ffill()

    idx = bars_1m.index
    o = bars_1m["open"].to_numpy(dtype=float)
    h = bars_1m["high"].to_numpy(dtype=float)
    l = bars_1m["low"].to_numpy(dtype=float)
    c = bars_1m["close"].to_numpy(dtype=float)
    atr_np = atr_line.to_numpy(dtype=float)
    sig = entry_signal.to_numpy(dtype=bool)

    trades: List[Trade] = []
    trade_id = 0

    in_pos = False
    entry_price = np.nan
    entry_ts: Optional[pd.Timestamp] = None
    stop_price = np.nan
    target_price = np.nan

    # Pending entry scheduled for a specific bar index
    pending = False
    pending_exec_i = -1
    pending_risk = np.nan  # points
    pending_entry_price = np.nan  # only used for signal_close mode
    pending_entry_ts: Optional[pd.Timestamp] = None

    for i in range(len(idx)):
        ts = idx[i]

        # 1) Execute pending entry if scheduled for this bar
        if (not in_pos) and pending and i == pending_exec_i:
            if cfg.entry_at == "next_open":
                entry_price = float(o[i])
                entry_ts = ts
            else:  # signal_close
                entry_price = float(pending_entry_price)
                entry_ts = pending_entry_ts

            stop_price = entry_price - float(pending_risk)
            target_price = entry_price + (cfg.rr * float(pending_risk))

            in_pos = True
            pending = False

            # For next_open mode, bracket is active immediately on the entry bar.
            # For signal_close mode, bracket becomes active starting the NEXT bar (avoid intra-bar ambiguity).
            if cfg.entry_at == "next_open":
                exit_price, exit_reason = _check_exit_long(open_p=float(o[i]), high=float(h[i]), low=float(l[i]), stop=stop_price, target=target_price)
                if exit_price is not None:
                    pnl_points = float(exit_price - entry_price)
                    pnl_dollars = pnl_points * cfg.qty * cfg.contract_multiplier

                    trades.append(Trade(
                        trade_id=trade_id,
                        symbol=symbol,
                        direction="LONG",
                        qty=cfg.qty,
                        entry_ts=entry_ts,
                        entry_price=float(entry_price),
                        stop_price=float(stop_price),
                        target_price=float(target_price),
                        exit_ts=ts,
                        exit_price=float(exit_price),
                        exit_reason=exit_reason,
                        pnl_points=pnl_points,
                        pnl_dollars=pnl_dollars,
                    ))
                    trade_id += 1
                    in_pos = False
                    entry_price = np.nan
                    entry_ts = None
                    stop_price = np.nan
                    target_price = np.nan

        # 2) If in position, evaluate exit on this bar
        if in_pos:
            exit_price, exit_reason = _check_exit_long(open_p=float(o[i]), high=float(h[i]), low=float(l[i]), stop=stop_price, target=target_price)
            if exit_price is not None:
                pnl_points = float(exit_price - entry_price)
                pnl_dollars = pnl_points * cfg.qty * cfg.contract_multiplier

                trades.append(Trade(
                    trade_id=trade_id,
                    symbol=symbol,
                    direction="LONG",
                    qty=cfg.qty,
                    entry_ts=entry_ts,
                    entry_price=float(entry_price),
                    stop_price=float(stop_price),
                    target_price=float(target_price),
                    exit_ts=ts,
                    exit_price=float(exit_price),
                    exit_reason=exit_reason,
                    pnl_points=pnl_points,
                    pnl_dollars=pnl_dollars,
                ))
                trade_id += 1
                in_pos = False
                entry_price = np.nan
                entry_ts = None
                stop_price = np.nan
                target_price = np.nan

        # 3) If flat and no pending entry, check signal to schedule an entry
        if (not in_pos) and (not pending) and sig[i]:
            atr_val = float(atr_np[i])
            if np.isnan(atr_val) or atr_val <= 0:
                continue
            risk = cfg.atr_mult * atr_val  # points

            if cfg.entry_at == "next_open":
                if i >= len(idx) - 1:
                    continue  # no next bar available
                pending = True
                pending_exec_i = i + 1
                pending_risk = risk
                pending_entry_price = np.nan
                pending_entry_ts = None

            else:  # signal_close
                # Enter at this bar close, but bracket starts next bar.
                if i >= len(idx) - 1:
                    continue
                pending = True
                pending_exec_i = i + 1  # activate position next bar
                pending_risk = risk
                pending_entry_price = float(c[i])
                pending_entry_ts = ts

    trades_df = pd.DataFrame([t.to_dict() for t in trades])
    return BacktestResult(trades=trades_df)
