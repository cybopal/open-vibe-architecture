"""End-to-end tests for ``ova sync``."""

from __future__ import annotations

import shutil
from pathlib import Path

from ova.commands.sync import run as run_sync
from ova.yaml_io import load_yaml


def test_sync_creates_index_when_missing(tmp_arch: Path) -> None:
    summary = run_sync(tmp_arch, prune=False, dry_run=False)

    index_path = tmp_arch / "index.yaml"
    assert index_path.exists()
    index = load_yaml(index_path)
    assert index["schema_version"] == 1
    assert set(index["foundation_hashes"].keys()) == {
        "tech_stack",
        "coding_standards",
        "evolution",
        "governance",
    }
    assert dict(index["modules"]) == {}
    assert "arch_root" in summary
    assert "modules_added: 0" in summary


def test_sync_adds_new_modules_with_default_fields(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    make_module(tmp_arch, "cli/sync")

    summary = run_sync(tmp_arch, prune=False, dry_run=False)
    index = load_yaml(tmp_arch / "index.yaml")

    assert set(index["modules"].keys()) == {"cli/parser", "cli/sync"}
    for mod_id in ("cli/parser", "cli/sync"):
        entry = index["modules"][mod_id]
        assert entry["completion"] == "planned"
        assert entry["summary"] == ""
        assert entry["updated"]
        assert dict(entry["foundation_seen"]) == dict(index["foundation_hashes"])
    assert "modules_added: 2" in summary
    assert "+ cli/parser (sections: intent, structure, semantics, physical)" in summary


def test_sync_does_not_touch_user_owned_fields_on_existing_modules(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    index_path = tmp_arch / "index.yaml"
    text = index_path.read_text()
    text = text.replace("completion: planned", "completion: implemented")
    text = text.replace("summary: ''", "summary: 'the parser'")
    index_path.write_text(text)

    make_module(tmp_arch, "cli/lexer")
    run_sync(tmp_arch, prune=False, dry_run=False)

    index = load_yaml(index_path)
    assert index["modules"]["cli/parser"]["completion"] == "implemented"
    assert index["modules"]["cli/parser"]["summary"] == "the parser"


def test_sync_flags_orphans_without_prune(tmp_arch: Path, make_module) -> None:
    folder = make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    shutil.rmtree(folder)

    summary = run_sync(tmp_arch, prune=False, dry_run=False)
    index = load_yaml(tmp_arch / "index.yaml")

    assert "cli/parser" in index["modules"], "orphan must remain in index without --prune"
    assert "modules_orphan: 1" in summary
    assert "use --prune" in summary


def test_sync_prune_removes_orphans(tmp_arch: Path, make_module) -> None:
    folder = make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    shutil.rmtree(folder)

    summary = run_sync(tmp_arch, prune=True, dry_run=False)
    index = load_yaml(tmp_arch / "index.yaml")

    assert "cli/parser" not in index["modules"]
    assert "modules_pruned: 1" in summary


def test_sync_dry_run_does_not_write(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    summary = run_sync(tmp_arch, prune=False, dry_run=True)

    assert "[dry-run]" in summary
    assert not (tmp_arch / "index.yaml").exists()


def test_sync_detects_foundation_hash_change(tmp_arch: Path) -> None:
    run_sync(tmp_arch, prune=False, dry_run=False)
    (tmp_arch / "tech_stack.md").write_text("# tech_stack\nnow with content\n", encoding="utf-8")

    summary = run_sync(tmp_arch, prune=False, dry_run=False)
    assert "foundation_hashes_changed" in summary
    assert "tech_stack" in summary


def test_sync_is_byte_idempotent_when_nothing_changed(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    before = (tmp_arch / "index.yaml").read_bytes()

    run_sync(tmp_arch, prune=False, dry_run=False)
    after = (tmp_arch / "index.yaml").read_bytes()

    assert before == after, "no-op sync must produce a byte-identical index.yaml"


def test_sync_namespace_folder_is_skipped(tmp_arch: Path, make_module) -> None:
    """A folder containing only subfolders (no section md) is a namespace, not a module."""
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    index = load_yaml(tmp_arch / "index.yaml")
    assert "cli" not in index["modules"]
    assert "cli/parser" in index["modules"]


def test_sync_recognises_partial_section_set(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser", sections=("intent", "structure"))
    summary = run_sync(tmp_arch, prune=False, dry_run=False)
    assert "+ cli/parser (sections: intent, structure)" in summary
