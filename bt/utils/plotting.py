from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go


def save_trade_chart(
    bars: pd.DataFrame,
    entry_ts: pd.Timestamp,
    exit_ts: pd.Timestamp,
    entry_price: float,
    stop_price: float,
    target_price: float,
    exit_price: float,
    out_path: Path,
    title: str = "",
    pad_bars: int = 200,
) -> None:
    """Save a PNG chart for a single trade using Plotly.

    Notes:
    - Requires the Plotly image export engine. Easiest is: `pip install -U kaleido`
    - We keep it simple: close line + horizontal levels + entry/exit markers.
    """
    if bars is None or len(bars) == 0:
        return

    idx = bars.index

    def _nearest_loc(ts: pd.Timestamp) -> int:
        if ts in idx:
            return int(idx.get_loc(ts))
        return int(idx.get_indexer([ts], method="nearest")[0])

    entry_i = _nearest_loc(entry_ts)
    exit_i = _nearest_loc(exit_ts)

    left = max(0, min(entry_i, exit_i) - pad_bars)
    right = min(len(idx) - 1, max(entry_i, exit_i) + pad_bars)

    window = bars.iloc[left : right + 1]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=window.index,
        y=window["close"],
        mode="lines",
        name="close",
    ))

    # Horizontal levels
    for y, name in [
        (entry_price, "entry"),
        (stop_price, "stop"),
        (target_price, "target"),
        (exit_price, "exit"),
    ]:
        fig.add_hline(y=y, line_width=1, annotation_text=name, annotation_position="top left")

    # Entry/exit markers
    fig.add_trace(go.Scatter(
        x=[entry_ts],
        y=[entry_price],
        mode="markers",
        name="entry_marker",
    ))
    fig.add_trace(go.Scatter(
        x=[exit_ts],
        y=[exit_price],
        mode="markers",
        name="exit_marker",
    ))

    if title:
        fig.update_layout(title=title)

    fig.update_layout(
        xaxis_title="Time (UTC)",
        yaxis_title="Price",
        showlegend=False,
        margin=dict(l=40, r=20, t=60, b=40),
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Write PNG (requires kaleido)
    fig.write_image(str(out_path))
