"""Tests for ``ova check``."""

from __future__ import annotations

import shutil
from pathlib import Path

from ova.commands.check import Finding
from ova.commands.check import run as run_check
from ova.commands.sync import run as run_sync


def _codes(findings: list[Finding]) -> list[str]:
    return [f.code for f in findings]


def test_clean_arch_with_synced_index_passes(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    assert findings == []


def test_missing_root_file_is_error(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    (tmp_arch / "tech_stack.md").unlink()

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    matching = [f for f in findings if f.code == "missing_root_file" and "tech_stack" in f.location]
    assert len(matching) == 1
    assert "tech_stack" in matching[0].fix


def test_missing_required_section_is_error(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser", sections=("intent", "structure"))
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    codes = _codes([f for f in findings if f.code == "missing_required_section"])
    assert codes.count("missing_required_section") == 2  # semantics + physical


def test_readme_module_needs_no_legacy_sections(tmp_arch: Path) -> None:
    """A v1.3 module is a single README.md; it must not trip missing_required_section."""
    folder = tmp_arch / "cli" / "parser"
    folder.mkdir(parents=True)
    (folder / "README.md").write_text("# cli/parser\n\nnarrative.\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    assert "missing_required_section" not in _codes(findings)


def test_missing_index_is_error(tmp_arch: Path) -> None:
    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    assert "missing_index" in _codes(findings)
    fix = next(f.fix for f in findings if f.code == "missing_index")
    assert "ova sync" in fix


def test_orphan_index_entry_is_warning(tmp_arch: Path, make_module) -> None:
    folder = make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    shutil.rmtree(folder)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    matches = [f for f in findings if f.code == "orphan_index_entry"]
    assert len(matches) == 1
    assert "cli/parser" in matches[0].location


def test_unregistered_module_is_warning(tmp_arch: Path, make_module) -> None:
    run_sync(tmp_arch, prune=False, dry_run=False)
    make_module(tmp_arch, "cli/parser")  # added after sync

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    matches = [f for f in findings if f.code == "unregistered_module"]
    assert len(matches) == 1
    assert matches[0].location == "cli/parser"


def test_broken_link_is_error(tmp_arch: Path, make_module) -> None:
    folder = make_module(tmp_arch, "cli/parser")
    (folder / "intent.md").write_text(
        "# parser intent\n\nDepends on [errors](../errors/structure.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    matches = [f for f in findings if f.code == "broken_link"]
    assert len(matches) == 1
    assert "../errors/structure.md" in matches[0].location


def test_broken_anchor_is_error(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    sync_mod = make_module(tmp_arch, "cli/sync")
    (parser / "structure.md").write_text(
        "# parser structure\n\nSee [sync intent](../sync/intent.md#tokens).\n",
        encoding="utf-8",
    )
    (sync_mod / "intent.md").write_text("# sync intent\n\n## overview\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    matches = [f for f in findings if f.code == "broken_anchor"]
    assert len(matches) == 1
    assert "tokens" in matches[0].detail


def test_valid_anchor_passes(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "structure.md").write_text(
        "# Parser structure\n\nDetails [in this file](#token-stream).\n\n## Token Stream\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    assert all(f.code != "broken_anchor" for f in findings)


def test_external_url_is_skipped(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "intent.md").write_text(
        "# intent\n\nSee [docs](https://example.com/docs).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, _ = run_check(tmp_arch)
    assert all(f.code not in {"broken_link", "broken_anchor"} for f in findings)


def test_link_inside_code_fence_is_ignored(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "intent.md").write_text(
        "# intent\n\n```markdown\n[bad](../does-not-exist.md)\n```\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    assert all(f.code != "broken_link" for f in findings)


def test_link_escaping_arch_is_warning(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "intent.md").write_text(
        "# intent\n\nSee [readme](../../../README.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 0
    assert "external_relative_link" in _codes(findings)


def test_render_includes_fix_for_every_finding(tmp_arch: Path) -> None:
    findings, _ = run_check(tmp_arch)
    from ova.commands.check import render

    output = render(findings, tmp_arch)
    for f in findings:
        assert f.code in output
        assert f.fix in output
    assert "summary:" in output


def test_structural_check_demo_contract(tmp_path: Path) -> None:
    package_root = Path(__file__).resolve().parents[1]
    demo_arch = package_root / "examples" / "structural-check-demo" / "arch"

    findings, exit_code = run_check(demo_arch)
    assert exit_code == 1
    assert findings == [
        Finding(
            severity="error",
            code="broken_link",
            location="widget/README.md -> ../contracts.md",
            detail="target file does not exist",
            fix="create contracts.md or fix the link",
        )
    ]

    fixed_arch = tmp_path / "arch"
    shutil.copytree(demo_arch, fixed_arch)
    (fixed_arch / "contracts.md").write_text("# Contracts\n", encoding="utf-8")

    fixed_findings, fixed_exit_code = run_check(fixed_arch)
    assert fixed_exit_code == 0
    assert fixed_findings == []


# ---- feature / todo cross-references -------------------------------------- #


def test_feature_module_missing_is_error(tmp_arch: Path, make_module) -> None:
    """Feature md frontmatter `modules:` listing an unregistered module fails check."""
    from ova.commands.feature import add as feature_add

    feature_add(tmp_arch, title="Send mail", modules=["mail"])  # mail/ doesn't exist
    run_sync(tmp_arch, prune=False, dry_run=False)
    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    assert "feature_module_missing" in _codes(findings)


def test_feature_module_present_passes(tmp_arch: Path, make_module) -> None:
    from ova.commands.feature import add as feature_add

    make_module(tmp_arch, "mail")
    feature_add(tmp_arch, title="Send mail", modules=["mail"])
    run_sync(tmp_arch, prune=False, dry_run=False)
    findings, exit_code = run_check(tmp_arch)
    assert "feature_module_missing" not in _codes(findings)


def test_todo_feature_missing_is_error(tmp_arch: Path, make_module) -> None:
    """Todo md frontmatter `feature:` pointing at an unknown feature fails check."""
    from ova.commands.todo import add as todo_add

    make_module(tmp_arch, "cli/parser")
    todo_add(tmp_arch, module_id="cli/parser", title="x", feature="F-999")
    run_sync(tmp_arch, prune=False, dry_run=False)
    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    assert "todo_feature_missing" in _codes(findings)


def test_todo_feature_present_passes(tmp_arch: Path, make_module) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.todo import add as todo_add

    make_module(tmp_arch, "cli/parser")
    feature_add(tmp_arch, title="Streaming")
    todo_add(tmp_arch, module_id="cli/parser", title="x", feature="F-001")
    run_sync(tmp_arch, prune=False, dry_run=False)
    findings, _ = run_check(tmp_arch)
    assert "todo_feature_missing" not in _codes(findings)


# ---- milestone ↔ feature checks ------------------------------------------- #


def test_dangling_feature_ref_is_error(tmp_arch: Path, make_module) -> None:
    """A milestone listing a feature id not in features.yaml fails check."""
    from ova.commands.roadmap import add as roadmap_add
    from ova.yaml_io import dump_yaml, load_yaml

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    # Inject a dangling id directly (bypass attach validation).
    rdoc = load_yaml(tmp_arch / "roadmap.yaml")
    rdoc["milestones"][0]["features"].append("F-099")
    dump_yaml(rdoc, tmp_arch / "roadmap.yaml")
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    assert exit_code == 1
    assert "dangling_feature_ref" in _codes(findings)


def test_feature_in_multiple_milestones_is_warning(tmp_arch: Path, make_module) -> None:
    """Same feature attached to 2+ active milestones triggers a warn."""
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import add as roadmap_add
    from ova.commands.roadmap import attach

    feature_add(tmp_arch, title="Shared")
    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    roadmap_add(tmp_arch, title="m2", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    attach(tmp_arch, milestone_id="m-002", feature_ids=["F-001"])
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, exit_code = run_check(tmp_arch)
    # warn-level → exit 0, but the code shows up
    assert exit_code == 0
    assert "feature_in_multiple_milestones" in _codes(findings)


def test_feature_in_done_milestones_does_not_warn(tmp_arch: Path, make_module) -> None:
    """If the second milestone is done/cancelled, we don't warn."""
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import add as roadmap_add
    from ova.commands.roadmap import attach, complete

    feature_add(tmp_arch, title="Shared")
    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    roadmap_add(tmp_arch, title="m2", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    attach(tmp_arch, milestone_id="m-002", feature_ids=["F-001"])
    complete(tmp_arch, milestone_id="m-002")
    run_sync(tmp_arch, prune=False, dry_run=False)

    findings, _ = run_check(tmp_arch)
    assert "feature_in_multiple_milestones" not in _codes(findings)
