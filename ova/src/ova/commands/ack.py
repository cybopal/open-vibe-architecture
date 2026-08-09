"""ova ack — bump foundation_seen on a module to current foundation_hashes.

Used after the agent has reviewed a foundation file change and decided either:
- the module is unaffected, or
- the module has been updated to match the new foundation.

Either way, ack confirms the module has caught up with the named foundation
hash(es), which clears the corresponding drift signal in ``ova audit``.
"""

from __future__ import annotations

from pathlib import Path

from ruamel.yaml.comments import CommentedMap

from ova.migrations import load_index
from ova.paths import FOUNDATION_FILES, INDEX_FILENAME
from ova.yaml_io import dump_yaml


def run(
    arch_root: Path,
    *,
    module_id: str,
    foundations: list[str] | None,
    ack_all: bool,
) -> str:
    """Bump ``modules[module_id].foundation_seen[name]`` to current hashes.

    Raises:
        FileNotFoundError: index.yaml does not exist.
        KeyError: module_id is not registered in index.yaml.
        ValueError: invalid foundation name(s), no current hash recorded,
            or neither --foundation nor --all was given.
    """
    index_path = arch_root / INDEX_FILENAME
    if not index_path.is_file():
        raise FileNotFoundError(f"index.yaml not found at {index_path}; run `ova sync` first")

    index = load_index(arch_root)
    modules = index.get("modules") or {}
    if module_id not in modules:
        raise KeyError(f"module {module_id!r} is not registered in index.yaml")
    foundation_hashes = index.get("foundation_hashes") or {}
    if not foundation_hashes:
        raise ValueError("no foundation_hashes recorded in index.yaml; run `ova sync` first")

    if ack_all:
        targets = sorted(
            foundation_hashes.keys(), key=lambda k: FOUNDATION_FILES.index(k) if k in FOUNDATION_FILES else 99
        )
    else:
        if not foundations:
            raise ValueError("specify at least one --foundation NAME (or pass --all)")
        invalid = [f for f in foundations if f not in FOUNDATION_FILES]
        if invalid:
            raise ValueError(f"unknown foundation name(s): {', '.join(invalid)}; valid: {', '.join(FOUNDATION_FILES)}")
        missing = [f for f in foundations if f not in foundation_hashes]
        if missing:
            raise ValueError(
                f"no current hash for foundation(s) {', '.join(missing)}; "
                f"the corresponding arch/<name>.md file may not exist"
            )
        targets = foundations

    entry = modules[module_id]
    seen = entry.get("foundation_seen")
    if seen is None:
        seen = CommentedMap()
        entry["foundation_seen"] = seen

    bumped: list[str] = []
    for name in targets:
        current = foundation_hashes[name]
        previous = seen.get(name)
        if previous == current:
            continue
        seen[name] = current
        bumped.append(f"{name}: {previous or '(none)'} -> {current}")

    if not bumped:
        return f"no_change: {module_id} foundation_seen already matches current hashes"

    dump_yaml(index, index_path)
    return "\n".join([f"ack: {module_id}"] + [f"  ~ {b}" for b in bumped])
