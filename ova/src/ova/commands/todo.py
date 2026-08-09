"""ova todo — manage persistent todos in arch/todo.yaml + arch/todos/<id>.md.

Persistent todos are the explicit, human/agent-recorded work items. They live
across sessions and have ids, modules, status, and optional MR links.

State split (per coding_standards.md "State files: yaml is the index, md is
the content"):

- ``arch/todo.yaml`` — ova-managed index. Per todo: id, path, status,
  created, completed, linked_mr. No prose, no acceptance criteria.
- ``arch/todos/<id>.md`` — agent-written content. YAML frontmatter
  (module, feature, type), H1 title, ``## Acceptance`` checklist,
  ``## Notes`` body.

Agents write the md; ova writes the yaml. Schema-1 todos (legacy: title +
notes inline in yaml) auto-migrate to schema-2 (md + yaml split) the next
time this module loads them.

Generated/transient todos (from `ova check` and `ova audit`) are NOT stored
here; those are computed on demand.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from ova import frontmatter
from ova.migrations import load_todo
from ova.paths import TODO_FILENAME, TODOS_DIRNAME
from ova.yaml_io import dump_yaml

VALID_STATUSES = ("open", "done", "abandoned")
VALID_TYPES = ("feature", "fix", "refactor", "chore", "docs")
SCHEMA_VERSION = 2
TODO_FRONTMATTER_KEYS = ("module", "feature", "type")
# MIGRATORS is defined at module bottom after the migrator functions; see
# _migrate_v1_to_v2 below. Map "from-version" → migrator(doc, arch_root).
# Framework dispatch lives in ova.migrations.

_H1_RE = re.compile(r"^#\s+(.*?)\s*$", re.MULTILINE)


# ---------------------------------------------------------------- yaml index --


def _empty_doc() -> CommentedMap:
    doc = CommentedMap()
    doc["schema_version"] = SCHEMA_VERSION
    doc["next_id"] = 1
    doc["todos"] = CommentedSeq()
    doc.yaml_set_start_comment("ova architecture todos\nAuto-managed by ova; do not hand-edit.\n")
    return doc


def _load_doc(arch_root: Path) -> CommentedMap:
    return load_todo(arch_root)


def _save_doc(doc: CommentedMap, arch_root: Path) -> None:
    dump_yaml(doc, arch_root / TODO_FILENAME)


def _next_id(doc: CommentedMap) -> str:
    n = int(doc.get("next_id", 1))
    doc["next_id"] = n + 1
    return f"t-{n:03d}"


def _find_todo(doc: CommentedMap, todo_id: str) -> CommentedMap:
    for entry in doc.get("todos") or []:
        if entry.get("id") == todo_id:
            return entry
    raise KeyError(f"todo {todo_id!r} not found in todo.yaml")


# ------------------------------------------------------------------ md files --


def _todo_md_path(arch_root: Path, entry: CommentedMap) -> Path:
    rel = str(entry.get("path") or f"{TODOS_DIRNAME}/{entry['id']}.md")
    return arch_root / rel


def _extract_h1(body: str) -> str:
    match = _H1_RE.search(body)
    return match.group(1).strip() if match else ""


def _read_todo_md(path: Path) -> tuple[dict[str, Any], str, str]:
    """Return (frontmatter, title, body) for a todo md file. Missing → empty."""
    if not path.is_file():
        return {}, "", ""
    fm, body = frontmatter.read(path)
    return fm, _extract_h1(body), body


def _build_todo_md(
    *,
    title: str,
    module: str,
    feature: str | None,
    type_: str | None,
    notes: str | None,
) -> str:
    fm_lines = ["---", f"module: {module}"]
    if feature:
        fm_lines.append(f"feature: {feature}")
    if type_:
        fm_lines.append(f"type: {type_}")
    fm_lines.append("---")
    fm_block = "\n".join(fm_lines)
    notes_block = (notes.strip() + "\n") if (notes and notes.strip()) else ""
    return (
        f"{fm_block}\n"
        f"\n"
        f"# {title}\n"
        f"\n"
        f"## Acceptance\n"
        f"\n"
        f"- [ ] (TODO: add machine-checkable bullets; see coding_standards.md)\n"
        f"\n"
        f"## Notes\n"
        f"\n"
        f"{notes_block}"
    )


def _rewrite_frontmatter(path: Path, updates: dict[str, Any]) -> None:
    """Rewrite frontmatter keys (module / feature / type); preserve body."""
    frontmatter.rewrite(path, updates, key_order=TODO_FRONTMATTER_KEYS)


# -------------------------------------------------------------------- migrate --


def _migrate_v1_to_v2(doc: CommentedMap, arch_root: Path) -> CommentedMap:
    """Split inline yaml fields into ``arch/todos/<id>.md`` + state-only yaml.

    Schema 1 carried `module`, `title`, `notes` inline in each todo entry.
    Schema 2 puts those in a per-todo md (frontmatter + H1 + ## Notes) and
    leaves yaml with just (id, path, status, created, completed, linked_mr).
    The framework saves the yaml at the end and stamps schema_version.
    """
    todos_dir = arch_root / TODOS_DIRNAME
    todos_dir.mkdir(parents=True, exist_ok=True)
    for entry in doc.get("todos") or []:
        todo_id = str(entry.get("id"))
        md_path = todos_dir / f"{todo_id}.md"
        if not md_path.is_file():
            content = _build_todo_md(
                title=str(entry.get("title", "(migrated)")),
                module=str(entry.get("module", "")),
                feature=None,
                type_=None,
                notes=str(entry.get("notes") or ""),
            )
            md_path.write_text(content, encoding="utf-8")
        # Replace yaml entry with state-only schema.
        new_entry = CommentedMap()
        new_entry["id"] = todo_id
        new_entry["path"] = f"{TODOS_DIRNAME}/{todo_id}.md"
        new_entry["status"] = str(entry.get("status", "open"))
        new_entry["created"] = str(entry.get("created", ""))
        if entry.get("status") in ("done", "abandoned"):
            new_entry["completed"] = str(entry.get("completed", ""))
        new_entry["linked_mr"] = str(entry.get("linked_mr") or "")
        entry.clear()
        for k, v in new_entry.items():
            entry[k] = v
    return doc


MIGRATORS = {1: _migrate_v1_to_v2}


# ------------------------------------------------------------------- view dto --


@dataclass(frozen=True)
class TodoView:
    id: str
    path: str
    module: str
    feature: str
    type: str
    status: str
    title: str
    created: str
    completed: str
    linked_mr: str


def _to_view(arch_root: Path, entry: CommentedMap) -> TodoView:
    md_path = _todo_md_path(arch_root, entry)
    frontmatter, title, _ = _read_todo_md(md_path)
    return TodoView(
        id=str(entry.get("id", "")),
        path=str(entry.get("path", "")),
        module=str(frontmatter.get("module") or ""),
        feature=str(frontmatter.get("feature") or ""),
        type=str(frontmatter.get("type") or ""),
        status=str(entry.get("status", "")),
        title=title,
        created=str(entry.get("created", "")),
        completed=str(entry.get("completed", "")),
        linked_mr=str(entry.get("linked_mr", "")),
    )


# ------------------------------------------------------------------- commands --


def add(
    arch_root: Path,
    *,
    module_id: str,
    title: str,
    feature: str | None = None,
    type_: str | None = None,
    notes: str | None = None,
) -> str:
    if not title.strip():
        raise ValueError("title must not be empty")
    if type_ is not None and type_ not in VALID_TYPES:
        raise ValueError(f"invalid --type {type_!r}; valid: {', '.join(VALID_TYPES)}")
    doc = _load_doc(arch_root)
    todo_id = _next_id(doc)
    md_rel = f"{TODOS_DIRNAME}/{todo_id}.md"
    md_path = arch_root / md_rel
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(
        _build_todo_md(
            title=title,
            module=module_id,
            feature=feature,
            type_=type_,
            notes=notes,
        ),
        encoding="utf-8",
    )

    entry = CommentedMap()
    entry["id"] = todo_id
    entry["path"] = md_rel
    entry["status"] = "open"
    entry["created"] = date.today().isoformat()
    entry["linked_mr"] = ""
    doc["todos"].append(entry)
    _save_doc(doc, arch_root)
    lines = [
        f"todo_added: {todo_id}",
        f"  path: {md_rel}",
        f"  module: {module_id}",
        f"  title: {title}",
    ]
    if feature:
        lines.append(f"  feature: {feature}")
    if type_:
        lines.append(f"  type: {type_}")
    lines.append(f"hint: edit {md_rel} to fill in ## Acceptance bullets")
    return "\n".join(lines)


def done(arch_root: Path, *, todo_id: str) -> str:
    doc = _load_doc(arch_root)
    todo = _find_todo(doc, todo_id)
    if todo.get("status") == "done":
        return f"no_change: {todo_id} already done"
    todo["status"] = "done"
    todo["completed"] = date.today().isoformat()
    _save_doc(doc, arch_root)
    return f"todo_done: {todo_id}"


def abandon(arch_root: Path, *, todo_id: str) -> str:
    doc = _load_doc(arch_root)
    todo = _find_todo(doc, todo_id)
    if todo.get("status") == "abandoned":
        return f"no_change: {todo_id} already abandoned"
    todo["status"] = "abandoned"
    todo["completed"] = date.today().isoformat()
    _save_doc(doc, arch_root)
    return f"todo_abandoned: {todo_id}"


def move(arch_root: Path, *, todo_id: str, new_module: str) -> str:
    doc = _load_doc(arch_root)
    todo = _find_todo(doc, todo_id)
    md_path = _todo_md_path(arch_root, todo)
    if not md_path.is_file():
        raise FileNotFoundError(f"todo md missing: {md_path}")
    frontmatter, _, _ = _read_todo_md(md_path)
    previous = str(frontmatter.get("module") or "")
    if previous == new_module:
        return f"no_change: {todo_id} already on module {new_module}"
    _rewrite_frontmatter(md_path, {"module": new_module})
    return f"todo_moved: {todo_id}\n  module: {previous} -> {new_module}"


def link_mr(arch_root: Path, *, todo_id: str, mr_url: str) -> str:
    doc = _load_doc(arch_root)
    todo = _find_todo(doc, todo_id)
    if todo.get("linked_mr") == mr_url:
        return f"no_change: {todo_id} already linked to {mr_url}"
    todo["linked_mr"] = mr_url
    _save_doc(doc, arch_root)
    return f"todo_linked: {todo_id}\n  linked_mr: {mr_url}"


def set_feature(arch_root: Path, *, todo_id: str, feature_id: str | None) -> str:
    """Set or clear the ``feature:`` frontmatter field on a todo md.

    Pass ``feature_id=None`` (CLI ``--clear``) to remove the field.
    Validates the feature exists in features.yaml when setting.
    """
    doc = _load_doc(arch_root)
    todo = _find_todo(doc, todo_id)
    md_path = _todo_md_path(arch_root, todo)
    if not md_path.is_file():
        raise FileNotFoundError(f"todo md missing: {md_path}")

    fm, _, _ = _read_todo_md(md_path)
    current = fm.get("feature")

    if feature_id is None:
        if current is None:
            return f"no_change: {todo_id} has no feature link"
        _rewrite_frontmatter(md_path, {"feature": None})
        return f"todo_feature_cleared: {todo_id}\n  was: {current}"

    if str(current) == feature_id:
        return f"no_change: {todo_id} already linked to feature {feature_id}"

    # Validate the feature exists.
    from ova.migrations import load_features

    feat_doc = load_features(arch_root)
    known = {str(e.get("id", "")) for e in (feat_doc.get("features") or [])}
    if feature_id not in known:
        raise KeyError(f"unknown_feature: {feature_id}")

    _rewrite_frontmatter(md_path, {"feature": feature_id})
    if current is None:
        return f"todo_feature_set: {todo_id}\n  feature: {feature_id}"
    return f"todo_feature_set: {todo_id}\n  feature: {current} -> {feature_id}"


def list_todos(
    arch_root: Path,
    *,
    show_all: bool,
    module_filter: str | None,
    as_json: bool,
) -> str:
    doc = _load_doc(arch_root)
    todos = [_to_view(arch_root, entry) for entry in (doc.get("todos") or [])]
    if not show_all:
        todos = [t for t in todos if t.status == "open"]
    if module_filter is not None:
        todos = [t for t in todos if t.module == module_filter]

    if as_json:
        return json.dumps(
            {
                "arch_root": str(arch_root),
                "todos": [asdict(t) for t in todos],
            },
            indent=2,
        )
    return _render_text(arch_root, todos, show_all=show_all, module_filter=module_filter)


def _render_text(
    arch_root: Path,
    todos: list[TodoView],
    *,
    show_all: bool,
    module_filter: str | None,
) -> str:
    filters = []
    if not show_all:
        filters.append("status=open")
    if module_filter is not None:
        filters.append(f"module={module_filter}")
    header = f"todos: {len(todos)}"
    if filters:
        header += f" (filter: {', '.join(filters)})"
    lines: list[str] = [f"arch_root: {arch_root}", header]
    if not todos:
        return "\n".join(lines)
    id_w = max(len(t.id) for t in todos)
    mod_w = max(len(t.module or "-") for t in todos)
    status_w = max(len(t.status) for t in todos)
    lines.append("")
    for t in todos:
        mod = t.module or "-"
        line = f"{t.id.ljust(id_w)}  {mod.ljust(mod_w)}  {t.status.ljust(status_w)}  {t.title}"
        lines.append(line)
        if t.linked_mr:
            lines.append(f"  {' ' * (id_w + 2)}linked_mr: {t.linked_mr}")
    return "\n".join(lines)
