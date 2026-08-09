"""Tests for ``ova board`` rendering."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ova.commands import feature as feature_cmd
from ova.commands import roadmap as roadmap_cmd
from ova.commands import todo as todo_cmd
from ova.commands.board import VALID_BY, render

# ---- helpers --------------------------------------------------------------- #


def _seed(arch_root: Path) -> None:
    """Seed a representative arch tree: one milestone, two features, two todos."""
    roadmap_cmd.add(arch_root, title="m1", target_date=None, notes=None)
    feature_cmd.add(arch_root, title="Send mail", modules=["mail"], tags=["mail"])
    feature_cmd.add(arch_root, title="Throttle", modules=["mail"], tags=["perf"])
    todo_cmd.add(arch_root, module_id="mail", title="hook smtplib", feature="F-001")
    todo_cmd.add(arch_root, module_id="mail", title="add backoff", feature="F-002")


# ---- by-mode rendering ----------------------------------------------------- #


def test_render_default_is_by_milestone(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch)
    assert "by: milestone" in out
    assert "milestone m-001" in out


def test_render_by_feature_groups_todos_under_their_feature(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch, by="feature")
    assert "feature F-001 — Send mail" in out
    assert "feature F-002 — Throttle" in out
    assert "todo t-001" in out
    assert "todo t-002" in out
    f1_pos = out.index("F-001")
    t1_pos = out.index("t-001")
    f2_pos = out.index("F-002")
    t2_pos = out.index("t-002")
    assert f1_pos < t1_pos < f2_pos < t2_pos


def test_render_by_tag_groups_features(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch, by="tag")
    assert "tag: mail" in out
    assert "tag: perf" in out


def test_render_by_module_includes_features_and_todos(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch, by="module")
    assert "module: mail" in out
    assert "feature F-001" in out
    assert "todo t-001" in out


def test_render_by_status_uses_feature_status_buckets(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch, by="status")
    assert "features [unverified]" in out
    assert "todos [open]" in out


def test_render_flat_lists_everything(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch, by="flat")
    assert "milestone m-001" in out
    assert "feature  F-001" in out
    assert "feature  F-002" in out
    assert "todo     t-001" in out
    assert "todo     t-002" in out


def test_render_rejects_invalid_by(tmp_arch: Path) -> None:
    with pytest.raises(ValueError, match="invalid --by"):
        render(tmp_arch, by="bogus")


def test_render_supports_all_documented_by_modes(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    for by in VALID_BY:
        out = render(tmp_arch, by=by)
        assert "arch_root:" in out


# ---- json snapshot --------------------------------------------------------- #


def test_render_json_returns_full_snapshot(tmp_arch: Path) -> None:
    _seed(tmp_arch)
    out = render(tmp_arch, by="milestone", as_json=True)
    parsed = json.loads(out)
    assert parsed["by"] == "milestone"
    assert len(parsed["milestones"]) == 1
    assert len(parsed["features"]) == 2
    assert len(parsed["todos"]) == 2
    assert parsed["features"][0]["id"] == "F-001"
    assert parsed["todos"][0]["feature"] == "F-001"


def test_render_empty_arch_returns_header_only(tmp_arch: Path) -> None:
    out = render(tmp_arch)
    assert "by: milestone" in out
    # body is just blank lines / no entities; header line still present
    assert "arch_root:" in out


# ---- new --by milestone semantics (post-attach) --------------------------- #


def test_render_by_milestone_lists_only_attached_features(tmp_arch: Path) -> None:
    """Features should only render under their attached milestone, not under every one."""
    from ova.commands.roadmap import add as roadmap_add
    from ova.commands.roadmap import attach

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    roadmap_add(tmp_arch, title="m2", target_date=None, notes=None)
    feature_cmd.add(tmp_arch, title="Send mail")
    feature_cmd.add(tmp_arch, title="Throttle")
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    attach(tmp_arch, milestone_id="m-002", feature_ids=["F-002"])

    out = render(tmp_arch, by="milestone")
    # F-001 should appear under m-001 but not m-002, and vice-versa.
    m1_block = out.split("milestone m-002")[0]
    m2_block = out.split("milestone m-002")[1]
    assert "F-001" in m1_block
    assert "F-001" not in m2_block
    assert "F-002" in m2_block
    assert "F-002" not in m1_block


def test_render_by_milestone_unaffiliated_block(tmp_arch: Path) -> None:
    from ova.commands.roadmap import add as roadmap_add

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    feature_cmd.add(tmp_arch, title="Lonely")  # not attached anywhere
    out = render(tmp_arch, by="milestone")
    assert "features without a milestone" in out
    assert "F-001" in out


def test_render_by_milestone_dangling_reference_warns_inline(tmp_arch: Path) -> None:
    """If roadmap.yaml lists a feature id not in features.yaml, render flags it."""
    from ova.commands.roadmap import add as roadmap_add
    from ova.yaml_io import dump_yaml, load_yaml

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    # Manually inject a dangling id into roadmap.yaml; bypass attach() validation.
    rdoc = load_yaml(tmp_arch / "roadmap.yaml")
    rdoc["milestones"][0]["features"].append("F-099")
    dump_yaml(rdoc, tmp_arch / "roadmap.yaml")

    out = render(tmp_arch, by="milestone")
    assert "F-099" in out
    assert "DANGLING" in out


def test_render_json_includes_feature_ids_and_unaffiliated(tmp_arch: Path) -> None:
    from ova.commands.roadmap import add as roadmap_add
    from ova.commands.roadmap import attach

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    feature_cmd.add(tmp_arch, title="Send mail")
    feature_cmd.add(tmp_arch, title="Lonely")
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])

    out = render(tmp_arch, by="milestone", as_json=True)
    parsed = json.loads(out)
    assert parsed["milestones"][0]["feature_ids"] == ["F-001"]
    assert parsed["unaffiliated_feature_ids"] == ["F-002"]
