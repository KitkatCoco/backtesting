from __future__ import annotations

from pathlib import Path
import pandas as pd
import plotly.graph_objects as go


def save_equity_curve_png(equity_df: pd.DataFrame, out_path: Path, title: str = "Equity Curve") -> None:
    if equity_df is None or len(equity_df) == 0:
        return

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=equity_df["exit_ts"], y=equity_df["equity_dollars"], mode="lines", name="equity"))
    fig.update_layout(title=title, xaxis_title="Time (UTC)", yaxis_title="PnL ($)", showlegend=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_image(str(out_path))
