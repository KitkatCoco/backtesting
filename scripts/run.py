from __future__ import annotations

import json
from pathlib import Path

from bt.utils.logging import setup_logging
from bt.runner.runner import Runner


def main() -> None:
    setup_logging()

    cfg_path = Path("configs/run.json")
    if not cfg_path.exists():
        raise FileNotFoundError("Missing configs/run.json.")

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    data_dir = Path(cfg["run"].get("data_dir", "data"))
    outputs_dir = Path(cfg["run"].get("outputs_dir", "outputs"))

    save_debug = bool(cfg["run"].get("save_debug", True))
    save_charts = bool(cfg["run"].get("save_charts", True))

    runner = Runner(data_dir=data_dir, outputs_dir=outputs_dir)
    run_cfg = runner.from_json(cfg)

    out_dir = runner.run_from_config(run_cfg, save_debug=save_debug, save_charts=save_charts)
    print(f"Saved run outputs to: {out_dir}")


if __name__ == "__main__":
    main()
