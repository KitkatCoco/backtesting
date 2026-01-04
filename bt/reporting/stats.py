from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any

import numpy as np
import pandas as pd


def _safe_div(a: float, b: float) -> float:
    return float(a / b) if b not in (0, 0.0) else float("nan")


def compute_trade_stats(trades: pd.DataFrame) -> Dict[str, Any]:
    """Compute basic performance statistics from a trades dataframe.

    Expected columns:
    - pnl_dollars, pnl_points, exit_reason, entry_ts, exit_ts
    """
    if trades is None or len(trades) == 0:
        return {
            "n_trades": 0,
            "total_pnl_dollars": 0.0,
            "avg_pnl_dollars": 0.0,
            "win_rate": float("nan"),
            "profit_factor": float("nan"),
            "max_drawdown_dollars": float("nan"),
            "sharpe_trade": float("nan"),
        }

    pnl = trades["pnl_dollars"].astype(float).to_numpy()
    total = float(np.sum(pnl))
    avg = float(np.mean(pnl))
    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]

    win_rate = float(np.mean(pnl > 0))
    gross_profit = float(np.sum(wins)) if len(wins) else 0.0
    gross_loss = float(-np.sum(losses)) if len(losses) else 0.0
    profit_factor = _safe_div(gross_profit, gross_loss) if gross_loss > 0 else float("inf")

    # Equity curve and max drawdown
    equity = np.cumsum(pnl)
    peak = np.maximum.accumulate(equity)
    drawdown = equity - peak
    max_dd = float(np.min(drawdown))  # negative number

    # Trade-level sharpe (not time-normalized)
    sharpe = _safe_div(float(np.mean(pnl)), float(np.std(pnl, ddof=1))) if len(pnl) > 1 else float("nan")

    exit_reason_counts = trades["exit_reason"].value_counts(dropna=False).to_dict()

    return {
        "n_trades": int(len(trades)),
        "total_pnl_dollars": total,
        "avg_pnl_dollars": avg,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "gross_profit_dollars": gross_profit,
        "gross_loss_dollars": gross_loss,
        "max_drawdown_dollars": max_dd,
        "sharpe_trade": sharpe,
        "exit_reason_counts": exit_reason_counts,
    }


def build_equity_curve(trades: pd.DataFrame) -> pd.DataFrame:
    """Build an equity curve series indexed by exit_ts."""
    if trades is None or len(trades) == 0:
        return pd.DataFrame(columns=["exit_ts", "equity_dollars"])

    df = trades.copy()
    df["exit_ts"] = pd.to_datetime(df["exit_ts"], utc=True)
    df = df.sort_values("exit_ts")
    df["equity_dollars"] = df["pnl_dollars"].astype(float).cumsum()
    return df[["exit_ts", "equity_dollars"]]
