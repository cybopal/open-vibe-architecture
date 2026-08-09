"""Tests for ``ova refactor mv``.

The whole point of mv is that ``ova check`` passes both before and after the
move, with zero broken links. Many of these tests assert that property
end-to-end.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ova.commands.check import run as run_check
from ova.commands.refactor import run as run_mv
from ova.commands.sync import run as run_sync
from ova.commands.todo import add as todo_add
from ova.yaml_io import load_yaml


def test_mv_simple_rename(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    result = run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    assert (tmp_arch / "cli" / "lexer" / "intent.md").is_file()
    assert not (tmp_arch / "cli" / "parser").exists()
    assert result.old_module_id == "cli/parser"
    assert result.new_module_id == "cli/lexer"


def test_mv_updates_index_yaml(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    index = load_yaml(tmp_arch / "index.yaml")
    assert "cli/parser" not in index["modules"]
    assert "cli/lexer" in index["modules"]


def test_mv_rewrites_inbound_relative_link(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    sync_mod = make_module(tmp_arch, "cli/sync")
    (sync_mod / "intent.md").write_text(
        "# sync intent\n\nDepends on [parser](../parser/structure.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    text = (tmp_arch / "cli" / "sync" / "intent.md").read_text()
    assert "../lexer/structure.md" in text
    assert "../parser/structure.md" not in text

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    assert all(f.code != "broken_link" for f in findings)


def test_mv_rewrites_outbound_link_when_module_moves(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "intent.md").write_text(
        "# intent\n\nFollows [tech_stack](../../tech_stack.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    # Move deeper, requiring an extra ../ in the rewritten link.
    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="core/legacy/lexer")

    text = (tmp_arch / "core" / "legacy" / "lexer" / "intent.md").read_text()
    assert "(../../../tech_stack.md)" in text
    assert "(../../tech_stack.md)" not in text

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0


def test_mv_preserves_intra_subtree_links(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "structure.md").write_text(
        "# structure\n\nSee [intent](intent.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    text = (tmp_arch / "cli" / "lexer" / "structure.md").read_text()
    assert "[intent](intent.md)" in text


def test_mv_preserves_anchors(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    sync_mod = make_module(tmp_arch, "cli/sync")
    (sync_mod / "intent.md").write_text(
        "# sync intent\n\nSee [tokens](../parser/structure.md#token-types).\n",
        encoding="utf-8",
    )
    (parser / "structure.md").write_text(
        "# parser structure\n\n## Token Types\n\nList of types.\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    text = (tmp_arch / "cli" / "sync" / "intent.md").read_text()
    assert "../lexer/structure.md#token-types" in text


def test_mv_renames_submodules_in_index(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    make_module(tmp_arch, "cli/parser/util")
    run_sync(tmp_arch, prune=False, dry_run=False)

    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="core/lexer")

    index = load_yaml(tmp_arch / "index.yaml")
    keys = set(index["modules"].keys())
    assert keys == {"core/lexer", "core/lexer/util"}


def test_mv_updates_todo_module_references(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    todo_add(tmp_arch, module_id="cli/parser", title="Add streaming")
    todo_add(tmp_arch, module_id="cli/parser/util", title="Helpers")
    todo_add(tmp_arch, module_id="cli/sync", title="Untouched")

    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    # Modules now live in each todo md's frontmatter; read them back.
    from ova import frontmatter

    doc = load_yaml(tmp_arch / "todo.yaml")
    modules = []
    for entry in doc["todos"]:
        md_path = tmp_arch / entry["path"]
        fm, _ = frontmatter.read(md_path)
        modules.append(fm["module"])
    assert sorted(modules) == ["cli/lexer", "cli/lexer/util", "cli/sync"]


def test_mv_skips_links_in_code_fences(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    sync_mod = make_module(tmp_arch, "cli/sync")
    (sync_mod / "intent.md").write_text(
        "# sync\n\n```markdown\n[example](../parser/intent.md)\n```\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    text = (tmp_arch / "cli" / "sync" / "intent.md").read_text()
    assert "../parser/intent.md" in text  # untouched in fence


def test_mv_destination_already_exists_raises(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    make_module(tmp_arch, "cli/lexer")
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(ValueError, match="already exists"):
        run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")


def test_mv_source_missing_raises(tmp_arch: Path) -> None:
    with pytest.raises(ValueError, match="source folder does not exist"):
        run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")


def test_mv_into_own_subtree_raises(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(ValueError, match="own subtree"):
        run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/parser/inner")


def test_mv_then_check_passes_end_to_end(tmp_arch: Path, make_module) -> None:
    """Whole-tree smoke: a module with submodules and inbound links, mv, then check."""
    parser = make_module(tmp_arch, "cli/parser")
    util = make_module(tmp_arch, "cli/parser/util")
    sync_mod = make_module(tmp_arch, "cli/sync")
    (parser / "structure.md").write_text(
        "# parser\n\nUses [util](util/intent.md).\nFollows [ts](../../tech_stack.md).\n",
        encoding="utf-8",
    )
    (util / "intent.md").write_text(
        "# util intent\n\nSee [parent](../intent.md).\n",
        encoding="utf-8",
    )
    (sync_mod / "intent.md").write_text(
        "# sync\n\nDepends on [parser](../parser/structure.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings_before, exit_before = run_check(tmp_arch)
    assert exit_before == 0
    assert all(f.code != "broken_link" for f in findings_before)

    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="core/lexer")
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings_after, exit_after = run_check(tmp_arch)
    assert exit_after == 0
    assert all(f.code not in {"broken_link", "broken_anchor", "missing_required_section"} for f in findings_after)


def test_mv_updates_feature_modules_references(tmp_arch: Path, make_module) -> None:
    """`ova refactor mv` rewrites feature md `modules:` lists for the renamed module."""
    from ova import frontmatter
    from ova.commands.feature import add as feature_add
    from ova.yaml_io import load_yaml

    make_module(tmp_arch, "cli/parser")
    make_module(tmp_arch, "cli/sync")
    feature_add(tmp_arch, title="Stream parsing", modules=["cli/parser", "cli/sync"])
    feature_add(tmp_arch, title="Untouched", modules=["cli/sync"])
    run_sync(tmp_arch, prune=False, dry_run=False)

    run_mv(tmp_arch, old_module_id="cli/parser", new_module_id="cli/lexer")

    doc = load_yaml(tmp_arch / "features.yaml")
    f1_path = tmp_arch / doc["features"][0]["path"]
    f2_path = tmp_arch / doc["features"][1]["path"]
    fm1, _ = frontmatter.read(f1_path)
    fm2, _ = frontmatter.read(f2_path)
    assert sorted(fm1["modules"]) == ["cli/lexer", "cli/sync"]
    assert fm2["modules"] == ["cli/sync"]
