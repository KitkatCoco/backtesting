from __future__ import annotations

import logging


def setup_logging(level: int = logging.INFO) -> None:
    fmt = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    logging.basicConfig(level=level, format=fmt)

    # Reduce extremely noisy third-party loggers
    for name in [
        "kaleido",
        "kaleido.kaleido",
        "kaleido._kaleido_tab",
        "choreographer",
        "choreographer.browser_async",
        "choreographer.utils._tmpfile",
        "choreographer.browsers.chromium",
    ]:
        logging.getLogger(name).setLevel(logging.WARNING)
