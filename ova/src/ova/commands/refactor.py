"""ova refactor mv — move a module folder and rewrite every relative link.

The whole point of locking cross-references to markdown relative paths
(milestone0) is that ``ova check`` can verify the topology — but only if the
agent / human can rename or move modules without manually rewriting every
link. ``mv`` does that:

1. Move ``arch/<old>/`` to ``arch/<new>/`` (creates intermediate dirs as needed).
2. For every md file in arch/, replace any relative link whose target — or
   whose own location — moves with the new relative path.
3. Re-key the matching entries in ``index.yaml`` so the module id reflects the
   new path (recursively for submodules under the moved folder).
4. Rewrite ``module:`` references in ``todo.yaml`` to the new ids.

Anchors are preserved. Links inside code fences are skipped. Cross-references
that already happen to be byte-identical after the move (e.g. sibling links
inside the moving subtree) are left alone.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from ruamel.yaml.comments import CommentedMap

from ova import frontmatter
from ova.commands.feature import FEATURE_FRONTMATTER_KEYS
from ova.commands.todo import TODO_FRONTMATTER_KEYS
from ova.fs_scan import scan_modules
from ova.migrations import load_features, load_index, load_todo
from ova.paths import FEATURES_FILENAME, INDEX_FILENAME, TODO_FILENAME
from ova.topology import _LINK_RE, is_external_url
from ova.yaml_io import dump_yaml


@dataclass(frozen=True)
class MoveResult:
    old_module_id: str
    new_module_id: str
    moved_root: Path
    submodule_renames: list[tuple[str, str]]
    rewritten_files: list[Path]
    todo_updates: int
    feature_updates: int


def _rename_id(module_id: str, old_root: str, new_root: str) -> str | None:
    """Map a module id under ``old_root`` to its new value, or None if unaffected."""
    if module_id == old_root:
        return new_root
    if module_id.startswith(old_root + "/"):
        return new_root + module_id[len(old_root) :]
    return None


def _moved_path(p: Path, old_path: Path, new_path: Path) -> Path:
    """If ``p`` is inside ``old_path``, return its location after the move."""
    try:
        rel = p.relative_to(old_path)
    except ValueError:
        return p
    return new_path / rel


def _rewrite_text(
    text: str,
    md_old: Path,
    md_new: Path,
    old_path: Path,
    new_path: Path,
) -> tuple[str, int]:
    """Return ``(new_text, n_rewrites)``. Code fences are preserved untouched."""
    out_chunks: list[str] = []
    in_fence = False
    rewrites = 0
    md_old_parent = md_old.parent
    md_new_parent = md_new.parent
    for raw_line in text.splitlines(keepends=True):
        stripped = raw_line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            out_chunks.append(raw_line)
            continue
        if in_fence:
            out_chunks.append(raw_line)
            continue

        new_line, line_rewrites = _rewrite_line(raw_line, md_old_parent, md_new_parent, old_path, new_path)
        out_chunks.append(new_line)
        rewrites += line_rewrites
    return "".join(out_chunks), rewrites


def _rewrite_line(
    line: str,
    md_old_parent: Path,
    md_new_parent: Path,
    old_path: Path,
    new_path: Path,
) -> tuple[str, int]:
    rewrites = 0

    def repl(match):
        nonlocal rewrites
        text_part = match.group(1)
        target = match.group(2)
        if is_external_url(target):
            return match.group(0)
        path_part, _, anchor = target.partition("#")
        if not path_part:
            return match.group(0)
        try:
            old_target_abs = (md_old_parent / path_part).resolve()
        except OSError:
            return match.group(0)
        new_target_abs = _moved_path(old_target_abs, old_path, new_path)
        if old_target_abs == new_target_abs and md_old_parent == md_new_parent:
            return match.group(0)
        try:
            new_relative = os.path.relpath(new_target_abs, md_new_parent)
        except ValueError:
            return match.group(0)
        new_relative = new_relative.replace(os.sep, "/")
        new_target = f"{new_relative}#{anchor}" if anchor else new_relative
        if new_target == target:
            return match.group(0)
        rewrites += 1
        return f"[{text_part}]({new_target})"

    new_line = _LINK_RE.sub(repl, line)
    return new_line, rewrites


def _is_under(p: Path, root: Path) -> bool:
    try:
        p.relative_to(root)
        return True
    except ValueError:
        return False


def run(arch_root: Path, *, old_module_id: str, new_module_id: str) -> MoveResult:
    """Move ``arch/<old_module_id>/`` to ``arch/<new_module_id>/`` and rewrite refs.

    Raises:
        ValueError: source missing, destination exists, or the move is invalid
            (cyclic, escapes arch/, identical paths).
    """
    old_module_id = old_module_id.strip("/")
    new_module_id = new_module_id.strip("/")
    if not old_module_id or not new_module_id:
        raise ValueError("module ids must be non-empty relative paths under arch/")
    if old_module_id == new_module_id:
        raise ValueError("source and destination ids are identical")

    arch_root_resolved = arch_root.resolve()
    old_path = (arch_root / old_module_id).resolve()
    new_path = (arch_root / new_module_id).resolve()

    if not _is_under(old_path, arch_root_resolved) or not _is_under(new_path, arch_root_resolved):
        raise ValueError("module ids must stay within arch/")
    if not old_path.is_dir():
        raise ValueError(f"source folder does not exist: arch/{old_module_id}")
    if new_path.exists():
        raise ValueError(f"destination already exists: arch/{new_module_id} (remove or rename it first)")
    if _is_under(new_path, old_path):
        raise ValueError(f"cannot move arch/{old_module_id} into its own subtree (arch/{new_module_id})")

    # Collect submodule ids under the moving root before we touch the filesystem.
    pre_move_modules = scan_modules(arch_root)
    affected_renames: list[tuple[str, str]] = []
    for module in pre_move_modules:
        renamed = _rename_id(module.id, old_module_id, new_module_id)
        if renamed and renamed != module.id:
            affected_renames.append((module.id, renamed))

    # Step 1: rewrite link text in every md under arch/.
    rewritten_files: list[Path] = []
    for md_path in sorted(arch_root.rglob("*.md")):
        md_resolved = md_path.resolve()
        md_new_resolved = _moved_path(md_resolved, old_path, new_path)
        text = md_path.read_text(encoding="utf-8")
        new_text, rewrites = _rewrite_text(
            text,
            md_old=md_resolved,
            md_new=md_new_resolved,
            old_path=old_path,
            new_path=new_path,
        )
        if rewrites:
            md_path.write_text(new_text, encoding="utf-8")
            rewritten_files.append(md_path)

    # Step 2: move the directory.
    new_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(old_path), str(new_path))

    # Step 3: re-key index.yaml entries.
    index_path = arch_root / INDEX_FILENAME
    if index_path.is_file():
        index = load_index(arch_root)
        if index is not None and isinstance(index.get("modules"), CommentedMap):
            modules = index["modules"]
            renamed_map = CommentedMap()
            for mod_id in list(modules.keys()):
                target_id = _rename_id(mod_id, old_module_id, new_module_id) or mod_id
                renamed_map[target_id] = modules[mod_id]
            # Replace contents while keeping the same map object so comments persist.
            modules.clear()
            for k, v in renamed_map.items():
                modules[k] = v
            dump_yaml(index, index_path)

    # Step 4: rewrite each todo md's `module:` frontmatter under the moved root.
    # In schema 2 the module association lives in arch/todos/<id>.md frontmatter,
    # not in todo.yaml. The yaml entries point at md paths; we walk those and
    # rewrite when the frontmatter `module:` falls under the renamed prefix.
    todo_updates = 0
    todo_path = arch_root / TODO_FILENAME
    if todo_path.is_file():
        doc = load_todo(arch_root)
        for entry in doc.get("todos") or []:
            md_rel = entry.get("path")
            if not isinstance(md_rel, str):
                continue
            md_path = arch_root / md_rel
            if not md_path.is_file():
                continue
            fm, _ = frontmatter.read(md_path)
            cur = fm.get("module")
            if not isinstance(cur, str):
                continue
            renamed = _rename_id(cur, old_module_id, new_module_id)
            if renamed and renamed != cur:
                frontmatter.rewrite(md_path, {"module": renamed}, key_order=TODO_FRONTMATTER_KEYS)
                todo_updates += 1

    # Step 5: rewrite feature md `modules:` lists. features.yaml itself is
    # state-only; the module references live in each feature md frontmatter.
    feature_updates = 0
    features_path = arch_root / FEATURES_FILENAME
    if features_path.is_file():
        features_doc = load_features(arch_root)
        for entry in features_doc.get("features") or []:
            md_rel = entry.get("path")
            if not isinstance(md_rel, str):
                continue
            md_path = arch_root / md_rel
            if not md_path.is_file():
                continue
            fm, _ = frontmatter.read(md_path)
            cur_modules = fm.get("modules") or []
            if not isinstance(cur_modules, list):
                continue
            new_modules: list[str] = []
            entry_changed = False
            for mod in cur_modules:
                mod_str = str(mod)
                renamed = _rename_id(mod_str, old_module_id, new_module_id)
                if renamed and renamed != mod_str:
                    new_modules.append(renamed)
                    entry_changed = True
                else:
                    new_modules.append(mod_str)
            if entry_changed:
                frontmatter.rewrite(md_path, {"modules": new_modules}, key_order=FEATURE_FRONTMATTER_KEYS)
                feature_updates += 1

    return MoveResult(
        old_module_id=old_module_id,
        new_module_id=new_module_id,
        moved_root=new_path,
        submodule_renames=affected_renames,
        rewritten_files=rewritten_files,
        todo_updates=todo_updates,
        feature_updates=feature_updates,
    )


def render(result: MoveResult, arch_root: Path) -> str:
    lines: list[str] = [
        f"arch_root: {arch_root}",
        f"refactor_mv: {result.old_module_id} -> {result.new_module_id}",
        f"submodules_renamed: {len(result.submodule_renames)}",
    ]
    for old, new in result.submodule_renames:
        lines.append(f"  ~ {old} -> {new}")
    lines.append(f"md_files_rewritten: {len(result.rewritten_files)}")
    for path in result.rewritten_files:
        lines.append(f"  ~ {path.relative_to(arch_root).as_posix()}")
    lines.append(f"todo_module_updates: {result.todo_updates}")
    lines.append(f"feature_module_updates: {result.feature_updates}")
    return "\n".join(lines)
