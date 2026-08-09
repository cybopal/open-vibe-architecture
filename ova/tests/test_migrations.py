"""Tests for ova.migrations dispatch framework."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from ova.migrations import IncompatibleSchemaError, load_index, load_roadmap, load_todo, migrate_doc
from ova.yaml_io import dump_yaml, load_yaml, make_yaml


def _seed_yaml(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    yaml = make_yaml()
    path.write_text(body, encoding="utf-8")
    # Round-trip once to guarantee the file is in canonical form.
    doc = yaml.load(path.read_text(encoding="utf-8"))
    dump_yaml(doc, path)


# ---- migrate_doc framework primitives -------------------------------------- #


def test_migrate_doc_at_target_version_is_no_op(tmp_path: Path) -> None:
    save_path = tmp_path / "thing.yaml"
    yaml = make_yaml()
    doc = yaml.load("schema_version: 3\npayload: hello\n")
    dump_yaml(doc, save_path)
    before = save_path.read_bytes()

    out = migrate_doc(
        doc, arch_root=tmp_path, save_path=save_path, target_version=3, migrators={}, file_label="thing.yaml"
    )

    assert out is doc
    assert save_path.read_bytes() == before, "no migration needed → no write"


def test_migrate_doc_walks_steps_and_saves_once(tmp_path: Path) -> None:
    save_path = tmp_path / "thing.yaml"
    yaml = make_yaml()
    doc = yaml.load("schema_version: 1\npayload: hello\n")
    dump_yaml(doc, save_path)

    calls: list[int] = []

    def m1(d, _):
        calls.append(1)
        d["payload"] = d["payload"] + " v2"
        return d

    def m2(d, _):
        calls.append(2)
        d["payload"] = d["payload"] + " v3"
        return d

    out = migrate_doc(
        doc,
        arch_root=tmp_path,
        save_path=save_path,
        target_version=3,
        migrators={1: m1, 2: m2},
        file_label="thing.yaml",
    )

    assert calls == [1, 2]
    assert out["schema_version"] == 3
    assert out["payload"] == "hello v2 v3"

    on_disk = load_yaml(save_path)
    assert on_disk["schema_version"] == 3


def test_migrate_doc_missing_migrator_just_bumps_version(tmp_path: Path) -> None:
    """Adding schema_version to a v0 file with no structural migration is fine."""
    save_path = tmp_path / "thing.yaml"
    yaml = make_yaml()
    doc = yaml.load("payload: hello\n")  # no schema_version → treated as 0
    dump_yaml(doc, save_path)

    migrate_doc(doc, arch_root=tmp_path, save_path=save_path, target_version=1, migrators={}, file_label="thing.yaml")

    on_disk = load_yaml(save_path)
    assert on_disk["schema_version"] == 1
    assert on_disk["payload"] == "hello"


def test_migrate_doc_rejects_future_version(tmp_path: Path) -> None:
    save_path = tmp_path / "thing.yaml"
    yaml = make_yaml()
    doc = yaml.load("schema_version: 99\npayload: from-future\n")
    dump_yaml(doc, save_path)

    with pytest.raises(IncompatibleSchemaError, match="newer than this ova supports"):
        migrate_doc(
            doc, arch_root=tmp_path, save_path=save_path, target_version=2, migrators={}, file_label="thing.yaml"
        )


# ---- per-file loaders: missing-file path ----------------------------------- #


def test_load_index_missing_returns_empty_doc(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    arch_root.mkdir()
    index = load_index(arch_root)
    assert index["schema_version"] == 1
    assert index["modules"] is not None
    assert len(index["modules"]) == 0
    # Must NOT have side-effected: file does not exist after a missing-file load.
    assert not (arch_root / "index.yaml").exists()


def test_load_todo_missing_returns_empty_doc(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    arch_root.mkdir()
    doc = load_todo(arch_root)
    assert doc["schema_version"] == 2
    assert len(doc["todos"]) == 0
    assert not (arch_root / "todo.yaml").exists()


def test_load_roadmap_missing_returns_empty_doc(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    arch_root.mkdir()
    doc = load_roadmap(arch_root)
    assert doc["schema_version"] == 2
    assert len(doc["milestones"]) == 0
    assert not (arch_root / "roadmap.yaml").exists()


# ---- per-file loaders: forward-compat refusal ------------------------------ #


def test_load_index_refuses_future_schema(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "index.yaml",
        textwrap.dedent(
            """\
            schema_version: 99
            modules: {}
            foundation_hashes: {}
            """
        ),
    )
    with pytest.raises(IncompatibleSchemaError, match="newer than this ova supports"):
        load_index(arch_root)


def test_load_todo_refuses_future_schema(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "todo.yaml",
        textwrap.dedent(
            """\
            schema_version: 99
            next_id: 1
            todos: []
            """
        ),
    )
    with pytest.raises(IncompatibleSchemaError, match="newer than this ova supports"):
        load_todo(arch_root)


def test_load_roadmap_refuses_future_schema(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "roadmap.yaml",
        textwrap.dedent(
            """\
            schema_version: 99
            next_id: 1
            milestones: []
            """
        ),
    )
    with pytest.raises(IncompatibleSchemaError, match="newer than this ova supports"):
        load_roadmap(arch_root)


# ---- per-file loaders: v0 (no schema_version) auto-stamps ------------------ #


def test_load_index_v0_no_schema_field_gets_stamped(tmp_path: Path) -> None:
    """Files written by very old ova may lack schema_version; treat as v0."""
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "index.yaml",
        textwrap.dedent(
            """\
            modules: {}
            foundation_hashes: {}
            """
        ),
    )
    index = load_index(arch_root)
    assert index["schema_version"] == 1
    on_disk = load_yaml(arch_root / "index.yaml")
    assert on_disk["schema_version"] == 1


def test_load_roadmap_v0_no_schema_field_gets_stamped(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "roadmap.yaml",
        textwrap.dedent(
            """\
            next_id: 1
            milestones: []
            """
        ),
    )
    doc = load_roadmap(arch_root)
    assert doc["schema_version"] == 2
    on_disk = load_yaml(arch_root / "roadmap.yaml")
    assert on_disk["schema_version"] == 2


# ---- todo schema 1→2 migration through the framework ---------------------- #


def test_load_todo_migrates_schema_1_to_2(tmp_path: Path) -> None:
    """End-to-end: schema-1 todo.yaml goes through migrations.load_todo and
    arrives as schema-2 (yaml index pruned + arch/todos/<id>.md generated)."""
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "todo.yaml",
        textwrap.dedent(
            """\
            schema_version: 1
            next_id: 2
            todos:
              - id: t-001
                module: cli/parser
                status: open
                created: '2026-04-01'
                title: Old work item
                notes: 'Decision: pick A over B'
                linked_mr: ''
            """
        ),
    )

    doc = load_todo(arch_root)

    assert doc["schema_version"] == 2
    entry = doc["todos"][0]
    assert "title" not in entry
    assert "module" not in entry
    assert "notes" not in entry
    assert entry["path"] == "todos/t-001.md"

    md = (arch_root / "todos" / "t-001.md").read_text(encoding="utf-8")
    assert "# Old work item" in md
    assert "Decision: pick A over B" in md
    assert "module: cli/parser" in md


def test_load_todo_migration_is_idempotent(tmp_path: Path) -> None:
    arch_root = tmp_path / "arch"
    _seed_yaml(
        arch_root / "todo.yaml",
        textwrap.dedent(
            """\
            schema_version: 1
            next_id: 2
            todos:
              - id: t-001
                module: cli/parser
                status: open
                created: '2026-04-01'
                title: Old
                notes: ''
                linked_mr: ''
            """
        ),
    )
    load_todo(arch_root)
    after_first = (arch_root / "todo.yaml").read_bytes()
    load_todo(arch_root)
    after_second = (arch_root / "todo.yaml").read_bytes()
    assert after_first == after_second
