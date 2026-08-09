"""Single ruamel.yaml round-trip instance and atomic write helpers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML


def make_yaml() -> YAML:
    yaml = YAML(typ="rt")
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.width = 4096
    return yaml


_YAML = make_yaml()


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return _YAML.load(handle)


def dump_yaml(data: Any, path: Path) -> None:
    """Atomically write yaml `data` to `path`, preserving comments and key order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as handle:
            _YAML.dump(data, handle)
        os.replace(tmp, path)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise
