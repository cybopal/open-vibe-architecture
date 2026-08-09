"""YAML frontmatter helpers for markdown files used as content stores.

`arch/todos/<id>.md` (and, in future, `arch/<module>/features/<id>.md`)
open with a small YAML block delimited by ``---`` lines:

    ---
    module: ova/commands
    feature: F-001
    ---

    # title

    body...

This module provides the minimum read/write helpers. Callers that need to
walk many md files keep their own iteration; this module just handles one
file at a time.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ova.yaml_io import make_yaml

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


def parse_text(text: str) -> tuple[dict[str, Any], str]:
    """Split a md document into (frontmatter dict, body). Returns ({}, text) when absent."""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    yaml = make_yaml()
    frontmatter = yaml.load(match.group(1)) or {}
    body = text[match.end() :]
    return dict(frontmatter), body


def read(path: Path) -> tuple[dict[str, Any], str]:
    """Convenience: read a file and parse_text its contents."""
    if not path.is_file():
        return {}, ""
    return parse_text(path.read_text(encoding="utf-8"))


def rewrite(path: Path, updates: dict[str, Any], *, key_order: tuple[str, ...] | None = None) -> bool:
    """Apply ``updates`` to the frontmatter of ``path``; preserve body verbatim.

    ``updates`` values that are ``None`` remove the key. Returns True if
    anything actually changed (file is rewritten only on change).

    ``key_order`` controls serialization order; keys outside it are appended
    in their existing order.
    """
    text = path.read_text(encoding="utf-8")
    frontmatter, body = parse_text(text)
    changed = False
    for key, value in updates.items():
        if value is None:
            if key in frontmatter:
                del frontmatter[key]
                changed = True
        elif frontmatter.get(key) != value:
            frontmatter[key] = value
            changed = True
    if not changed:
        return False
    ordered = list(key_order or ())
    fm_lines = ["---"]
    for key in ordered:
        if frontmatter.get(key) is not None:
            fm_lines.append(f"{key}: {frontmatter[key]}")
    for key, value in frontmatter.items():
        if key in ordered:
            continue
        if value is None:
            continue
        fm_lines.append(f"{key}: {value}")
    fm_lines.append("---")
    fm_block = "\n".join(fm_lines)
    new_text = fm_block + ("\n" + body if not body.startswith("\n") else body)
    path.write_text(new_text, encoding="utf-8")
    return True
