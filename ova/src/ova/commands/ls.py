"""ova ls — query registered modules from index.yaml."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from ova.migrations import load_index

VALID_COMPLETIONS = ("planned", "partial", "implemented", "diverged", "deprecated")


@dataclass(frozen=True)
class ModuleRow:
    id: str
    completion: str
    updated: str
    summary: str


def _load_rows(arch_root: Path, completion_filter: str | None) -> list[ModuleRow]:
    index = load_index(arch_root)
    modules = index.get("modules") or {}
    rows: list[ModuleRow] = []
    for mod_id in sorted(modules.keys()):
        entry = modules[mod_id] or {}
        completion = str(entry.get("completion", ""))
        if completion_filter and completion != completion_filter:
            continue
        rows.append(
            ModuleRow(
                id=mod_id,
                completion=completion,
                updated=str(entry.get("updated", "")),
                summary=str(entry.get("summary", "")),
            )
        )
    return rows


def run(arch_root: Path, *, completion_filter: str | None, as_json: bool) -> str:
    rows = _load_rows(arch_root, completion_filter)
    if as_json:
        return json.dumps(
            {
                "arch_root": str(arch_root),
                "modules": [asdict(r) for r in rows],
            },
            indent=2,
        )
    return _render_text(arch_root, rows, completion_filter)


def _render_text(arch_root: Path, rows: list[ModuleRow], completion_filter: str | None) -> str:
    lines: list[str] = [f"arch_root: {arch_root}", f"modules: {len(rows)}"]
    if completion_filter:
        lines[-1] = f"modules: {len(rows)} (filter: completion={completion_filter})"
    if not rows:
        return "\n".join(lines)
    id_width = max(len(r.id) for r in rows)
    completion_width = max(len(r.completion) for r in rows)
    updated_width = max(len(r.updated) for r in rows)
    lines.append("")
    for r in rows:
        line = f"{r.id.ljust(id_width)}  {r.completion.ljust(completion_width)}  {r.updated.ljust(updated_width)}"
        if r.summary:
            line += f"  {r.summary}"
        lines.append(line)
    return "\n".join(lines)
