from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Literal

import pandas as pd

from bt.utils.imports import load_callable

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class AlignSpec:
    mode: Literal["same_tf", "merge_asof"] = "same_tf"
    shift_bars: int = 0  # shift condition forward by N bars on its own timeframe BEFORE alignment


@dataclass(frozen=True)
class ConditionConfig:
    id: str
    callable_ref: str
    timeframe: str
    params: Dict[str, Any]
    align: AlignSpec
    edge: Literal["raw", "rising"] = "raw"
    extend_bars: int = 0


def _align_merge_asof(higher_tf_series: pd.Series, exec_index: pd.DatetimeIndex) -> pd.Series:
    left = pd.DataFrame({"ts": exec_index})
    right = pd.DataFrame({"ts": higher_tf_series.index, "v": higher_tf_series.values}).sort_values("ts")

    merged = pd.merge_asof(
        left.sort_values("ts"),
        right,
        on="ts",
        direction="backward",
        allow_exact_matches=True,
    )
    return pd.Series(merged["v"].to_numpy(), index=exec_index)


def _apply_edge(raw: pd.Series, edge: str) -> pd.Series:
    raw = raw.astype(bool).fillna(False)
    if edge == "raw":
        return raw
    if edge == "rising":
        return (raw & (~raw.shift(1).fillna(False))).astype(bool)
    raise ValueError("edge must be 'raw' or 'rising'")


def _extend_true(sig: pd.Series, n: int) -> pd.Series:
    if n <= 0:
        return sig.astype(bool)
    rev = sig.astype(int)[::-1]
    ext = rev.rolling(window=n + 1, min_periods=1).max()[::-1].astype(bool)
    return ext


def build_entry_signal_from_config(
    bars_by_tf: Dict[str, pd.DataFrame],
    exec_timeframe: str,
    conditions: List[ConditionConfig],
) -> tuple[pd.Series, pd.DataFrame]:
    """Compute entry signal on execution timeframe by combining all conditions with AND."""
    if exec_timeframe not in bars_by_tf:
        raise KeyError(f"Missing execution timeframe bars: {exec_timeframe}")

    exec_index = bars_by_tf[exec_timeframe].index
    aligned_cols: Dict[str, pd.Series] = {}

    for cc in conditions:
        if cc.timeframe not in bars_by_tf:
            raise KeyError(f"Missing bars for condition '{cc.id}' timeframe '{cc.timeframe}'")

        bars = bars_by_tf[cc.timeframe]
        fn = load_callable(cc.callable_ref)
        _LOGGER.info("Computing condition %s (%s) on %s", cc.id, cc.callable_ref, cc.timeframe)

        raw = fn(bars, cc.params)
        if not isinstance(raw, pd.Series):
            raise TypeError(f"Condition {cc.id} must return pandas Series")

        raw = _apply_edge(raw, cc.edge)

        if cc.align.shift_bars:
            raw = raw.shift(cc.align.shift_bars).fillna(False).astype(bool)

        raw = _extend_true(raw, cc.extend_bars)

        if cc.timeframe == exec_timeframe or cc.align.mode == "same_tf":
            aligned = raw.reindex(exec_index).fillna(False).astype(bool)
        else:
            aligned = _align_merge_asof(raw, exec_index).fillna(False).astype(bool)

        aligned.name = cc.id
        aligned_cols[cc.id] = aligned

    debug_df = pd.DataFrame(aligned_cols, index=exec_index)

    if not aligned_cols:
        entry = pd.Series(False, index=exec_index, name="entry_signal")
        return entry, debug_df

    entry = pd.concat(aligned_cols.values(), axis=1).all(axis=1).astype(bool)
    entry.name = "entry_signal"
    return entry, debug_df
