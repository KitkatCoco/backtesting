from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from bt.data.store import BarStore, DataRequest
from bt.simulation.simulator import ExecutionConfig, run_long_only_bracket_strategy
from bt.strategy.signal_engine import AlignSpec, ConditionConfig, build_entry_signal_from_config
from bt.utils.plotting import save_trade_chart
from bt.reporting.stats import compute_trade_stats, build_equity_curve
from bt.reporting.plots import save_equity_curve_png

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunConfig:
    symbol: str
    years: List[int]
    exec_timeframe: str
    signal_timeframes: List[str]
    execution: ExecutionConfig
    conditions: List[ConditionConfig]


class Runner:
    def __init__(self, data_dir: Path, outputs_dir: Path):
        self.store = BarStore(data_dir=data_dir)
        self.outputs_dir = Path(outputs_dir)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _parse_years(run_cfg: Dict[str, Any]) -> List[int]:
        if "years" in run_cfg:
            yrs = run_cfg["years"]
            if isinstance(yrs, list):
                return [int(y) for y in yrs]
            if isinstance(yrs, dict):
                y0 = int(yrs["start"])
                y1 = int(yrs["end"])
                if y1 < y0:
                    raise ValueError("run.years.end must be >= run.years.start")
                return list(range(y0, y1 + 1))
            raise TypeError("run.years must be a list or an object {start,end}")

        if "year" in run_cfg:
            y = run_cfg["year"]
            if isinstance(y, list):
                return [int(v) for v in y]
            return [int(y)]

        raise KeyError("Config must include run.year or run.years")

    @staticmethod
    def from_json(cfg: Dict[str, Any]) -> RunConfig:
        symbol = cfg["run"]["symbol"]
        years = Runner._parse_years(cfg["run"])

        exec_tf = cfg["run"]["timeframes"]["execution"]
        sig_tfs = list(cfg["run"]["timeframes"]["signal"])
        if exec_tf not in sig_tfs:
            sig_tfs.append(exec_tf)

        exec_cfg = ExecutionConfig(**cfg["execution"])

        conds: List[ConditionConfig] = []
        for c in cfg["strategy"]["conditions"]:
            align_dict = c.get("align", {})
            align = AlignSpec(
                mode=align_dict.get("mode", "same_tf"),
                shift_bars=int(align_dict.get("shift_bars", 0)),
            )
            conds.append(
                ConditionConfig(
                    id=c["id"],
                    callable_ref=c["callable"],
                    timeframe=c["timeframe"],
                    params=c.get("params", {}),
                    align=align,
                    edge=c.get("edge", "raw"),
                    extend_bars=int(c.get("extend_bars", 0)),
                )
            )

        return RunConfig(
            symbol=symbol,
            years=years,
            exec_timeframe=exec_tf,
            signal_timeframes=sig_tfs,
            execution=exec_cfg,
            conditions=conds,
        )

    def _compute_one_year(self, cfg: RunConfig, year: int) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.DataFrame]:
        tz = "UTC"
        start = pd.Timestamp(f"{year}-01-01", tz=tz)
        end = pd.Timestamp(f"{year}-12-31 23:59:59", tz=tz)

        bars_by_tf: Dict[str, pd.DataFrame] = {}
        warmup_start = pd.Timestamp(f"{year-1}-01-01", tz=tz)

        for tf in sorted(set(cfg.signal_timeframes)):
            tf_start = warmup_start if tf in {"1d", "1h"} else start
            bars_by_tf[tf] = self.store.load(DataRequest(symbol=cfg.symbol, timeframe=tf, start=tf_start, end=end))

        exec_bars = bars_by_tf[cfg.exec_timeframe]
        exec_bars = exec_bars.loc[(exec_bars.index >= start) & (exec_bars.index <= end)]
        bars_by_tf[cfg.exec_timeframe] = exec_bars

        entry_signal, debug_df = build_entry_signal_from_config(
            bars_by_tf=bars_by_tf,
            exec_timeframe=cfg.exec_timeframe,
            conditions=cfg.conditions,
        )

        _LOGGER.info("Running simulator for %s %d (%s)...", cfg.symbol, year, cfg.exec_timeframe)
        result = run_long_only_bracket_strategy(
            symbol=cfg.symbol,
            bars_1m=exec_bars,
            entry_signal=entry_signal,
            cfg=cfg.execution,
        )

        trades = result.trades.copy()
        if len(trades) > 0:
            trades["year"] = year

        return trades, debug_df, entry_signal, exec_bars

    def run_from_config(self, cfg: RunConfig, save_debug: bool = True, save_charts: bool = True) -> Path:
        years_sorted = sorted(cfg.years)
        y0, y1 = years_sorted[0], years_sorted[-1]
        run_name = f"{cfg.symbol.lower()}_{y0}-{y1}_{cfg.exec_timeframe}"
        out_dir = self.outputs_dir / run_name
        out_dir.mkdir(parents=True, exist_ok=True)

        all_trades: List[pd.DataFrame] = []
        all_debug: List[pd.DataFrame] = []
        all_entry: List[pd.Series] = []

        # For trade charts we need exec bars per year
        charts_dir = out_dir / "trade_charts"
        charts_dir.mkdir(parents=True, exist_ok=True)

        trade_id_offset = 0

        for year in years_sorted:
            trades, debug_df, entry_signal, exec_bars = self._compute_one_year(cfg, year=year)

            # re-id trades so they're unique across years
            if len(trades) > 0:
                trades = trades.copy()
                trades["trade_id"] = trades["trade_id"].astype(int) + trade_id_offset
                trade_id_offset = int(trades["trade_id"].max()) + 1

            all_trades.append(trades)

            if save_debug:
                debug_df = debug_df.copy()
                debug_df["year"] = year
                all_debug.append(debug_df)

                entry_s = entry_signal.astype(int).copy()
                entry_s.name = "entry_signal"
                entry_df = entry_s.to_frame()
                entry_df["year"] = year
                all_entry.append(entry_df["entry_signal"])

            if save_charts and len(trades) > 0:
                for _, row in trades.iterrows():
                    tid = int(row["trade_id"])
                    entry_ts = pd.to_datetime(row["entry_ts"], utc=True)
                    exit_ts = pd.to_datetime(row["exit_ts"], utc=True)

                    # filename includes year for readability
                    reason = str(row["exit_reason"])
                    pnl_pts = float(row["pnl_points"])
                    out_path = charts_dir / f"{cfg.symbol}_{year}_trade_{tid:05d}__{reason}__PnL__{pnl_pts:.2f}.png"

                    title = f"{cfg.symbol} {year} trade {tid} | {reason} | PnL {pnl_pts:.2f} pts"
                    save_trade_chart(
                        bars=exec_bars,
                        entry_ts=entry_ts,
                        exit_ts=exit_ts,
                        entry_price=float(row["entry_price"]),
                        stop_price=float(row["stop_price"]),
                        target_price=float(row["target_price"]),
                        exit_price=float(row["exit_price"]),
                        out_path=out_path,
                        title=title,
                        pad_bars=200,
                    )

        trades_all = pd.concat(all_trades, axis=0, ignore_index=True) if all_trades else pd.DataFrame()
        trades_path = out_dir / "trades.csv"
        trades_all.to_csv(trades_path, index=False)

        if save_debug and len(all_debug) > 0:
            debug_all = pd.concat(all_debug, axis=0)
            debug_all.to_csv(out_dir / "signals_debug.csv", index=True)

        # Performance stats + equity curve
        stats = compute_trade_stats(trades_all) if len(trades_all) > 0 else compute_trade_stats(pd.DataFrame())
        (out_dir / "stats.json").write_text(pd.Series(stats).to_json(indent=2), encoding="utf-8")

        equity_df = build_equity_curve(trades_all)
        equity_df.to_csv(out_dir / "equity_curve.csv", index=False)
        if len(equity_df) > 0:
            save_equity_curve_png(equity_df, out_dir / "equity_curve.png", title=f"{cfg.symbol} {y0}-{y1} Equity Curve")

        return out_dir
