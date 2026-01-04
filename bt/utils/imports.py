from __future__ import annotations

import importlib
from typing import Callable


def load_callable(ref: str) -> Callable:
    """Load a callable from a string reference.

    Supported formats:
    - 'package.module:function_name'  (recommended)
    - 'package.module.function_name'  (also supported)
    """
    if ":" in ref:
        mod_name, fn_name = ref.split(":", 1)
    else:
        # last dot as function separator
        parts = ref.split(".")
        if len(parts) < 2:
            raise ValueError(f"Invalid callable reference: {ref}")
        mod_name = ".".join(parts[:-1])
        fn_name = parts[-1]

    mod = importlib.import_module(mod_name)
    fn = getattr(mod, fn_name, None)
    if fn is None or not callable(fn):
        raise AttributeError(f"Callable not found: {ref}")
    return fn
