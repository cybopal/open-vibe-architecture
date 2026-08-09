"""Schema-version dispatch framework for arch/ yaml files.

Each yaml file under ``arch/`` (`index.yaml`, `todo.yaml`, `roadmap.yaml`)
carries an explicit ``schema_version`` integer. When ova evolves the
shape of one of these files, it bumps the constant in the relevant
command module and writes a migration function for the previous version.

This module owns the **dispatch**: load the file, look at its
``schema_version``, walk forward through registered migrators, save back
to disk. Per-file **schema knowledge** (what the v1 → v2 transformation
looks like) lives in the command module that owns the file
(`commands/todo.py`, `commands/sync.py`, `commands/roadmap.py`) — that
keeps schema details co-located with the code that consumes them.

Forward-compat: loading a file whose ``schema_version`` exceeds the
current ova's supported version raises ``IncompatibleSchemaError`` with
an "upgrade ova" hint. This is the one case where ova refuses to operate
rather than silently doing the wrong thing.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from ruamel.yaml.comments import CommentedMap

from ova.paths import FEATURES_FILENAME, INDEX_FILENAME, ROADMAP_FILENAME, TODO_FILENAME
from ova.yaml_io import dump_yaml, load_yaml

MigrationFn = Callable[[CommentedMap, Path], CommentedMap]


class IncompatibleSchemaError(RuntimeError):
    """Raised when a yaml file's schema_version is newer than this ova supports."""


def migrate_doc(
    doc: CommentedMap,
    *,
    arch_root: Path,
    save_path: Path,
    target_version: int,
    migrators: dict[int, MigrationFn],
    file_label: str,
) -> CommentedMap:
    """Walk ``doc`` forward from its current schema_version to ``target_version``.

    ``migrators`` maps "from-version" → migration function. Each function
    takes the doc at version N and returns the doc at version N+1; it
    may also write side files (e.g. ``arch/todos/<id>.md`` during the
    todo schema 1 → 2 migration). The framework saves the doc to
    ``save_path`` exactly once, at the end, if any migration ran.

    Raises ``IncompatibleSchemaError`` when the doc's version exceeds
    ``target_version`` (forward-compat guard).
    """
    current = int(doc.get("schema_version") or 0)
    if current > target_version:
        raise IncompatibleSchemaError(
            f"{file_label} schema_version={current} is newer than this ova supports "
            f"(latest={target_version}); upgrade ova or downgrade the file"
        )
    if current == target_version:
        return doc

    while current < target_version:
        migrator = migrators.get(current)
        if migrator is None:
            # No migration registered for this step. Treat as an additive
            # bump: just stamp the new version. This handles the common
            # case where a file was created before schema_version was
            # tracked (current == 0) and the v1 shape happens to match.
            doc["schema_version"] = current + 1
        else:
            doc = migrator(doc, arch_root)
            doc["schema_version"] = current + 1
        current += 1

    dump_yaml(doc, save_path)
    return doc


def _load_with_migration(
    arch_root: Path,
    *,
    filename: str,
    target_version: int,
    migrators: dict[int, MigrationFn],
    on_missing: Callable[[], CommentedMap],
) -> CommentedMap:
    path = arch_root / filename
    if not path.is_file():
        return on_missing()
    raw: Any = load_yaml(path)
    if raw is None:
        return on_missing()
    if not isinstance(raw, CommentedMap):
        raise ValueError(f"{filename} root must be a map; got {type(raw).__name__}")
    return migrate_doc(
        raw,
        arch_root=arch_root,
        save_path=path,
        target_version=target_version,
        migrators=migrators,
        file_label=filename,
    )


# ---- Per-file loaders --------------------------------------------------------
#
# These are thin shims that import the per-file constants and migrators from
# the command modules and run them through the framework. The command modules
# remain the home for schema knowledge; this module is purely dispatch.


def load_index(arch_root: Path) -> CommentedMap:
    """Load ``arch_root/index.yaml`` with auto-migration. Empty when missing."""
    from ova.commands import sync as sync_cmd

    return _load_with_migration(
        arch_root,
        filename=INDEX_FILENAME,
        target_version=sync_cmd.SCHEMA_VERSION,
        migrators=sync_cmd.MIGRATORS,
        on_missing=sync_cmd._empty_index,
    )


def load_todo(arch_root: Path) -> CommentedMap:
    """Load ``arch_root/todo.yaml`` with auto-migration. Empty when missing."""
    from ova.commands import todo as todo_cmd

    return _load_with_migration(
        arch_root,
        filename=TODO_FILENAME,
        target_version=todo_cmd.SCHEMA_VERSION,
        migrators=todo_cmd.MIGRATORS,
        on_missing=todo_cmd._empty_doc,
    )


def load_roadmap(arch_root: Path) -> CommentedMap:
    """Load ``arch_root/roadmap.yaml`` with auto-migration. Empty when missing."""
    from ova.commands import roadmap as roadmap_cmd

    return _load_with_migration(
        arch_root,
        filename=ROADMAP_FILENAME,
        target_version=roadmap_cmd.SCHEMA_VERSION,
        migrators=roadmap_cmd.MIGRATORS,
        on_missing=roadmap_cmd._empty_doc,
    )


def load_features(arch_root: Path) -> CommentedMap:
    """Load ``arch_root/features.yaml`` with auto-migration. Empty when missing."""
    from ova.commands import feature as feature_cmd

    return _load_with_migration(
        arch_root,
        filename=FEATURES_FILENAME,
        target_version=feature_cmd.SCHEMA_VERSION,
        migrators=feature_cmd.MIGRATORS,
        on_missing=feature_cmd._empty_doc,
    )
