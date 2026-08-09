"""Tests for ``ova todo`` (persistent todo CRUD with md+yaml split, schema 2)."""

from __future__ import annotations

import json
import textwrap
from datetime import date
from pathlib import Path

import pytest

from ova.commands.todo import (
    abandon,
    add,
    done,
    link_mr,
    list_todos,
    move,
)
from ova.yaml_io import dump_yaml, load_yaml, make_yaml

# ---- helpers ---------------------------------------------------------------- #


def _read_md(arch_root: Path, todo_id: str) -> str:
    return (arch_root / "todos" / f"{todo_id}.md").read_text(encoding="utf-8")


def _frontmatter(arch_root: Path, todo_id: str) -> dict[str, str]:
    text = _read_md(arch_root, todo_id)
    assert text.startswith("---\n"), "todo md must open with yaml frontmatter"
    end = text.index("\n---\n", 4)
    yaml = make_yaml()
    return dict(yaml.load(text[4:end]) or {})


# ---- add -------------------------------------------------------------------- #


def test_add_creates_yaml_entry_and_md_file(tmp_arch: Path) -> None:
    out = add(tmp_arch, module_id="cli/parser", title="First")

    assert "t-001" in out
    assert "todos/t-001.md" in out
    assert "edit todos/t-001.md" in out  # hint to fill in acceptance

    doc = load_yaml(tmp_arch / "todo.yaml")
    assert doc["schema_version"] == 2
    assert doc["next_id"] == 2
    entry = doc["todos"][0]
    assert entry["id"] == "t-001"
    assert entry["path"] == "todos/t-001.md"
    assert entry["status"] == "open"
    assert "title" not in entry  # title lives in md
    assert "module" not in entry  # module lives in md frontmatter

    md = _read_md(tmp_arch, "t-001")
    assert "# First\n" in md
    assert "## Acceptance" in md
    assert "## Notes" in md
    assert _frontmatter(tmp_arch, "t-001")["module"] == "cli/parser"


def test_add_writes_optional_feature_and_type_in_frontmatter(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Wire flag", feature="F-007", type_="feature")
    fm = _frontmatter(tmp_arch, "t-001")
    assert fm["feature"] == "F-007"
    assert fm["type"] == "feature"


def test_add_rejects_invalid_type(tmp_arch: Path) -> None:
    with pytest.raises(ValueError, match="invalid --type"):
        add(tmp_arch, module_id="cli/parser", title="X", type_="bogus")


def test_add_rejects_empty_title(tmp_arch: Path) -> None:
    with pytest.raises(ValueError):
        add(tmp_arch, module_id="cli/parser", title="   ")


def test_add_includes_notes_in_md_body(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="One", notes="Beware of races")
    md = _read_md(tmp_arch, "t-001")
    assert "Beware of races" in md


# ---- done / abandon -------------------------------------------------------- #


def test_done_marks_yaml_completed(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Work")
    done(tmp_arch, todo_id="t-001")

    doc = load_yaml(tmp_arch / "todo.yaml")
    entry = doc["todos"][0]
    assert entry["status"] == "done"
    assert entry["completed"] == date.today().isoformat()


def test_done_no_change_when_already_done(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Work")
    done(tmp_arch, todo_id="t-001")
    out = done(tmp_arch, todo_id="t-001")
    assert "no_change" in out


def test_abandon_marks_status(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Work")
    out = abandon(tmp_arch, todo_id="t-001")
    assert "abandoned" in out
    doc = load_yaml(tmp_arch / "todo.yaml")
    assert doc["todos"][0]["status"] == "abandoned"


# ---- move (rewrites md frontmatter, not yaml) ------------------------------ #


def test_move_rewrites_md_frontmatter_module(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Work")
    out = move(tmp_arch, todo_id="t-001", new_module="cli/lexer")
    assert "cli/parser -> cli/lexer" in out

    assert _frontmatter(tmp_arch, "t-001")["module"] == "cli/lexer"
    md = _read_md(tmp_arch, "t-001")
    assert "# Work\n" in md  # body preserved
    assert "## Acceptance" in md


def test_move_no_change_when_target_matches(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Work")
    out = move(tmp_arch, todo_id="t-001", new_module="cli/parser")
    assert "no_change" in out


# ---- link-mr --------------------------------------------------------------- #


def test_link_mr_records_url(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Work")
    out = link_mr(tmp_arch, todo_id="t-001", mr_url="https://example.com/pr/42")
    assert "https://example.com/pr/42" in out
    doc = load_yaml(tmp_arch / "todo.yaml")
    assert doc["todos"][0]["linked_mr"] == "https://example.com/pr/42"


def test_unknown_id_raises_keyerror(tmp_arch: Path) -> None:
    with pytest.raises(KeyError):
        done(tmp_arch, todo_id="t-999")


# ---- list ------------------------------------------------------------------ #


def test_list_default_excludes_done_and_abandoned(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="Open one")
    add(tmp_arch, module_id="cli/parser", title="Done one")
    done(tmp_arch, todo_id="t-002")
    add(tmp_arch, module_id="cli/parser", title="Abandoned one")
    abandon(tmp_arch, todo_id="t-003")

    out = list_todos(tmp_arch, show_all=False, module_filter=None, as_json=False)
    assert "todos: 1" in out
    assert "Open one" in out
    assert "Done one" not in out
    assert "Abandoned one" not in out


def test_list_reads_module_and_title_from_md(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="From md")
    out = list_todos(tmp_arch, show_all=True, module_filter=None, as_json=False)
    assert "cli/parser" in out
    assert "From md" in out


def test_list_filters_by_module(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="One")
    add(tmp_arch, module_id="cli/sync", title="Two")
    out = list_todos(tmp_arch, show_all=False, module_filter="cli/parser", as_json=False)
    assert "todos: 1 (filter: status=open, module=cli/parser)" in out
    assert "One" in out
    assert "Two" not in out


def test_list_json_includes_frontmatter_fields(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="One", feature="F-007", type_="feature")
    out = list_todos(tmp_arch, show_all=False, module_filter=None, as_json=True)
    parsed = json.loads(out)
    todo = parsed["todos"][0]
    assert todo["id"] == "t-001"
    assert todo["title"] == "One"
    assert todo["module"] == "cli/parser"
    assert todo["feature"] == "F-007"
    assert todo["type"] == "feature"
    assert todo["path"] == "todos/t-001.md"


def test_list_handles_missing_todo_file(tmp_arch: Path) -> None:
    out = list_todos(tmp_arch, show_all=True, module_filter=None, as_json=False)
    assert "todos: 0" in out


def test_list_does_not_mutate_yaml(tmp_arch: Path) -> None:
    add(tmp_arch, module_id="cli/parser", title="One")
    before = (tmp_arch / "todo.yaml").read_bytes()
    list_todos(tmp_arch, show_all=False, module_filter=None, as_json=False)
    after = (tmp_arch / "todo.yaml").read_bytes()
    assert before == after


# ---- migration: schema 1 → schema 2 ---------------------------------------- #


def _seed_schema1(arch_root: Path) -> None:
    """Write a schema-1 todo.yaml directly (mimics pre-Phase-A.1 state)."""
    yaml = make_yaml()
    text = textwrap.dedent(
        """\
        # ova architecture todos
        # Auto-managed by ova; do not hand-edit.
        schema_version: 1
        next_id: 3
        todos:
          - id: t-001
            module: cli/parser
            status: done
            created: '2026-04-01'
            title: Old work item
            notes: 'Decision: pick A over B'
            linked_mr: 'https://example.com/pr/1'
            completed: '2026-04-15'
          - id: t-002
            module: cli/sync
            status: open
            created: '2026-04-20'
            title: Still open
            notes: ''
            linked_mr: ''
        """
    )
    arch_root.mkdir(parents=True, exist_ok=True)
    doc = yaml.load(text)
    dump_yaml(doc, arch_root / "todo.yaml")


def test_migration_rewrites_yaml_and_creates_md(tmp_arch: Path) -> None:
    _seed_schema1(tmp_arch)
    # Trigger migration via list (any read path works).
    list_todos(tmp_arch, show_all=True, module_filter=None, as_json=False)

    doc = load_yaml(tmp_arch / "todo.yaml")
    assert doc["schema_version"] == 2

    t1 = doc["todos"][0]
    assert "title" not in t1
    assert "module" not in t1
    assert "notes" not in t1
    assert t1["path"] == "todos/t-001.md"
    assert t1["status"] == "done"
    assert t1["completed"] == "2026-04-15"
    assert t1["linked_mr"] == "https://example.com/pr/1"

    md1 = _read_md(tmp_arch, "t-001")
    assert "# Old work item" in md1
    assert "Decision: pick A over B" in md1
    assert _frontmatter(tmp_arch, "t-001")["module"] == "cli/parser"

    t2 = doc["todos"][1]
    assert "completed" not in t2  # still open

    md2 = _read_md(tmp_arch, "t-002")
    assert "# Still open" in md2


def test_migration_is_idempotent(tmp_arch: Path) -> None:
    _seed_schema1(tmp_arch)
    list_todos(tmp_arch, show_all=True, module_filter=None, as_json=False)
    after_first = (tmp_arch / "todo.yaml").read_bytes()
    list_todos(tmp_arch, show_all=True, module_filter=None, as_json=False)
    after_second = (tmp_arch / "todo.yaml").read_bytes()
    assert after_first == after_second


def test_migration_preserves_existing_md_files(tmp_arch: Path) -> None:
    """If a user pre-creates `arch/todos/<id>.md` between schema 1 and a later
    invocation, the migration must not clobber it."""
    _seed_schema1(tmp_arch)
    todos_dir = tmp_arch / "todos"
    todos_dir.mkdir()
    custom = "---\nmodule: hand/edited\n---\n\n# Hand-edited\n"
    (todos_dir / "t-001.md").write_text(custom, encoding="utf-8")

    list_todos(tmp_arch, show_all=True, module_filter=None, as_json=False)

    assert (todos_dir / "t-001.md").read_text(encoding="utf-8") == custom


# ---- set-feature ----------------------------------------------------------- #


def test_set_feature_links_to_existing_feature(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.todo import set_feature

    feature_add(tmp_arch, title="A")
    add(tmp_arch, module_id="cli/parser", title="Work")
    out = set_feature(tmp_arch, todo_id="t-001", feature_id="F-001")
    assert "feature: F-001" in out
    fm = _frontmatter(tmp_arch, "t-001")
    assert fm["feature"] == "F-001"


def test_set_feature_clear_removes_field(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.todo import set_feature

    feature_add(tmp_arch, title="A")
    add(tmp_arch, module_id="cli/parser", title="Work", feature="F-001")
    out = set_feature(tmp_arch, todo_id="t-001", feature_id=None)
    assert "todo_feature_cleared" in out
    fm = _frontmatter(tmp_arch, "t-001")
    assert "feature" not in fm


def test_set_feature_rejects_unknown_feature(tmp_arch: Path) -> None:
    from ova.commands.todo import set_feature

    add(tmp_arch, module_id="cli/parser", title="Work")
    with pytest.raises(KeyError, match="unknown_feature"):
        set_feature(tmp_arch, todo_id="t-001", feature_id="F-999")


def test_set_feature_no_change_when_already_linked(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.todo import set_feature

    feature_add(tmp_arch, title="A")
    add(tmp_arch, module_id="cli/parser", title="Work", feature="F-001")
    out = set_feature(tmp_arch, todo_id="t-001", feature_id="F-001")
    assert "no_change" in out
