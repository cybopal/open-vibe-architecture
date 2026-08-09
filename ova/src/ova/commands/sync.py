"""ova sync — mirror arch/ folder topology into index.yaml.

Sync is structural: it adds new module entries, refreshes foundation_hashes, and
optionally prunes orphans. It NEVER touches a module's user-owned fields
(``completion``, ``summary``, ``updated``, ``foundation_seen``); those are
mutated only by explicit commands like ``ova set`` / ``ova ack``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import date
from pathlib import Path

from ruamel.yaml.comments import CommentedMap

from ova.fs_scan import ModuleScan, scan_modules
from ova.migrations import load_index
from ova.paths import FOUNDATION_FILES, INDEX_FILENAME
from ova.yaml_io import dump_yaml

SCHEMA_VERSION = 1
COMPLETION_INLINE_COMMENT = "planned | partial | implemented | diverged | deprecated"

# Schema migrations for arch/index.yaml. Map of "from-version" → migrator.
# Empty today: index.yaml has been version-1 since inception. Future bumps
# add an entry here AND bump SCHEMA_VERSION above; migrations.migrate_doc
# walks each step and saves once at the end.
MIGRATORS: dict[int, Callable[[CommentedMap, Path], CommentedMap]] = {}


def _hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _today() -> str:
    return date.today().isoformat()


def _compute_foundation_hashes(arch_root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for stem in FOUNDATION_FILES:
        target = arch_root / f"{stem}.md"
        if target.is_file():
            hashes[stem] = _hash_file(target)
    return hashes


def _empty_index() -> CommentedMap:
    index = CommentedMap()
    index["schema_version"] = SCHEMA_VERSION
    index["foundation_hashes"] = CommentedMap()
    index["modules"] = CommentedMap()
    index.yaml_set_start_comment("ova architecture index\nAuto-managed by ova; do not hand-edit.\n")
    return index


def _new_module_entry(foundation_hashes: dict[str, str]) -> CommentedMap:
    entry = CommentedMap()
    entry["completion"] = "planned"
    entry.yaml_add_eol_comment(COMPLETION_INLINE_COMMENT, "completion")
    entry["summary"] = ""
    entry["updated"] = _today()
    seen = CommentedMap()
    for k, v in foundation_hashes.items():
        seen[k] = v
    entry["foundation_seen"] = seen
    return entry


def _diff_foundation_hashes(old: dict[str, str], new: dict[str, str]) -> list[str]:
    lines: list[str] = []
    keys = sorted(set(old) | set(new), key=lambda k: (FOUNDATION_FILES.index(k) if k in FOUNDATION_FILES else 99, k))
    for key in keys:
        before, after = old.get(key), new.get(key)
        if before == after:
            continue
        if before is None:
            lines.append(f"  ~ {key}: (new) -> {after}")
        elif after is None:
            lines.append(f"  ~ {key}: {before} -> (removed)")
        else:
            lines.append(f"  ~ {key}: {before} -> {after}")
    return lines


def run(arch_root: Path, *, prune: bool, dry_run: bool) -> str:
    """Reconcile ``arch_root`` filesystem with ``arch_root/index.yaml``.

    Returns a structured, agent-readable summary.
    """
    index_path = arch_root / INDEX_FILENAME
    index = load_index(arch_root)
    if index.get("modules") is None:
        index["modules"] = CommentedMap()
    if index.get("foundation_hashes") is None:
        index["foundation_hashes"] = CommentedMap()

    fs_modules: list[ModuleScan] = scan_modules(arch_root)
    fs_ids = {m.id for m in fs_modules}
    existing_ids = set(index["modules"].keys())

    new_hashes = _compute_foundation_hashes(arch_root)
    old_hashes = {k: index["foundation_hashes"][k] for k in index["foundation_hashes"].keys()}

    added: list[ModuleScan] = []
    for module in fs_modules:
        if module.id in existing_ids:
            continue
        index["modules"][module.id] = _new_module_entry(new_hashes)
        added.append(module)

    orphans = sorted(existing_ids - fs_ids)
    pruned: list[str] = []
    if prune:
        for orphan_id in orphans:
            del index["modules"][orphan_id]
            pruned.append(orphan_id)

    fh = index["foundation_hashes"]
    for k in list(fh.keys()):
        if k not in new_hashes:
            del fh[k]
    for k, v in new_hashes.items():
        fh[k] = v

    hash_diff = _diff_foundation_hashes(old_hashes, new_hashes)

    if not dry_run:
        dump_yaml(index, index_path)

    return _render_summary(
        arch_root=arch_root,
        added=added,
        orphans=[o for o in orphans if o not in pruned],
        pruned=pruned,
        hash_diff=hash_diff,
        index_path=index_path,
        dry_run=dry_run,
    )


def _render_summary(
    *,
    arch_root: Path,
    added: list[ModuleScan],
    orphans: list[str],
    pruned: list[str],
    hash_diff: list[str],
    index_path: Path,
    dry_run: bool,
) -> str:
    prefix = "[dry-run] " if dry_run else ""
    lines: list[str] = [
        f"{prefix}arch_root: {arch_root}",
        f"{prefix}modules_added: {len(added)}",
    ]
    for m in added:
        lines.append(f"  + {m.id} (sections: {', '.join(m.sections)})")
    if orphans:
        lines.append(f"{prefix}modules_orphan: {len(orphans)}")
        for o in orphans:
            lines.append(f"  - {o} (in index but not on disk; use --prune to remove)")
    if pruned:
        lines.append(f"{prefix}modules_pruned: {len(pruned)}")
        for p in pruned:
            lines.append(f"  - {p}")
    if hash_diff:
        lines.append(f"{prefix}foundation_hashes_changed: {len(hash_diff)}")
        lines.extend(hash_diff)
    if dry_run:
        lines.append(f"{prefix}index_written: (skipped)")
    else:
        lines.append(f"index_written: {index_path}")
    return "\n".join(lines)
