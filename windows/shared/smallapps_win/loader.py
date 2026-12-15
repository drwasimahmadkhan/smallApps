"""Load an app's modules by file path under a unique name (apps all have core.py)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def load(path: str | Path, name: str | None = None):
    path = Path(path).resolve()
    mod_name = name or f"smallapp_{path.parent.name.replace('-', '_')}_{path.stem}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    # let the module import its sibling core.py as `core`
    sys.path.insert(0, str(path.parent))
    try:
        if path.stem != "core" and (path.parent / "core.py").exists():
            sys.modules["core"] = load(path.parent / "core.py")
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(path.parent))
        if path.stem != "core":
            sys.modules.pop("core", None)
    return module
