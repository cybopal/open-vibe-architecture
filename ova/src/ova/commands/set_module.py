"""ova set — mutate user-owned fields on an existing module entry."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from ova.migrations import load_index
from ova.paths import INDEX_FILENAME
from ova.yaml_io import dump_yaml

VALID_COMPLETIONS = ("planned", "partial", "implemented", "diverged", "deprecated")


def _resolve_date(value: str) -> str:
    if value == "today":
        return date.today().isoformat()
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"--updated must be an ISO date (YYYY-MM-DD) or 'today'; got {value!r}") from exc
    return value


def run(
    arch_root: Path,
    *,
    module_id: str,
    completion: str | None,
    summary: str | None,
    updated: str | None,
) -> str:
    """Update one or more user-owned fields on ``modules[module_id]``.

    Raises:
        FileNotFoundError: index.yaml does not exist.
        KeyError: module_id is not registered in index.yaml.
        ValueError: invalid completion enum or malformed --updated.
    """
    index_path = arch_root / INDEX_FILENAME
    if not index_path.is_file():
        raise FileNotFoundError(f"index.yaml not found at {index_path}; run `ova sync` first")
    if completion is not None and completion not in VALID_COMPLETIONS:
        raise ValueError(f"--completion must be one of {', '.join(VALID_COMPLETIONS)}; got {completion!r}")

    index = load_index(arch_root)
    modules = index.get("modules") or {}
    if module_id not in modules:
        raise KeyError(
            f"module {module_id!r} is not registered in index.yaml; run `ova sync` after creating arch/{module_id}/"
        )

    entry = modules[module_id]
    changed: list[str] = []
    if completion is not None and entry.get("completion") != completion:
        entry["completion"] = completion
        changed.append(f"completion: {completion}")
    if summary is not None and entry.get("summary") != summary:
        entry["summary"] = summary
        changed.append(f"summary: {summary!r}")
    if updated is not None:
        resolved = _resolve_date(updated)
        if entry.get("updated") != resolved:
            entry["updated"] = resolved
            changed.append(f"updated: {resolved}")

    if not changed:
        return f"no_change: {module_id} already matches the requested fields"

    dump_yaml(index, index_path)
    return "\n".join([f"set: {module_id}"] + [f"  ~ {line}" for line in changed])
