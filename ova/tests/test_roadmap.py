"""Tests for ``ova roadmap``."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from ova.commands.roadmap import (
    add,
    cancel,
    complete,
    list_milestones,
    start,
)
from ova.yaml_io import load_yaml


def test_add_creates_milestone_with_planned_status(tmp_arch: Path) -> None:
    out = add(tmp_arch, title="Phase 0", target_date="2026-05-15", notes=None)
    assert "m-001" in out
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    entry = doc["milestones"][0]
    assert entry["id"] == "m-001"
    assert entry["status"] == "planned"
    assert entry["target_date"] == "2026-05-15"
    assert entry["completed_date"] == ""


def test_add_accepts_today_keyword(tmp_arch: Path) -> None:
    add(tmp_arch, title="Today", target_date="today", notes=None)
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert doc["milestones"][0]["target_date"] == date.today().isoformat()


def test_add_rejects_bad_date(tmp_arch: Path) -> None:
    with pytest.raises(ValueError, match="ISO"):
        add(tmp_arch, title="Bad", target_date="next-friday", notes=None)


def test_add_rejects_empty_title(tmp_arch: Path) -> None:
    with pytest.raises(ValueError):
        add(tmp_arch, title="   ", target_date=None, notes=None)


def test_start_marks_in_progress(tmp_arch: Path) -> None:
    add(tmp_arch, title="P0", target_date=None, notes=None)
    out = start(tmp_arch, milestone_id="m-001")
    assert "started" in out
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert doc["milestones"][0]["status"] == "in_progress"


def test_complete_records_today(tmp_arch: Path) -> None:
    add(tmp_arch, title="P0", target_date=None, notes=None)
    out = complete(tmp_arch, milestone_id="m-001")
    assert "completed_date" in out
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    entry = doc["milestones"][0]
    assert entry["status"] == "done"
    assert entry["completed_date"] == date.today().isoformat()


def test_cancel_marks_cancelled(tmp_arch: Path) -> None:
    add(tmp_arch, title="P0", target_date=None, notes=None)
    out = cancel(tmp_arch, milestone_id="m-001")
    assert "cancelled" in out
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert doc["milestones"][0]["status"] == "cancelled"


def test_unknown_id_raises_keyerror(tmp_arch: Path) -> None:
    with pytest.raises(KeyError):
        complete(tmp_arch, milestone_id="m-999")


def test_list_default_excludes_terminal_states(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", target_date=None, notes=None)
    add(tmp_arch, title="B", target_date=None, notes=None)
    add(tmp_arch, title="C", target_date=None, notes=None)
    complete(tmp_arch, milestone_id="m-001")
    cancel(tmp_arch, milestone_id="m-002")

    out = list_milestones(tmp_arch, show_all=False, as_json=False)
    assert "milestones: 1" in out


def test_list_all_includes_terminal_states(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", target_date=None, notes=None)
    complete(tmp_arch, milestone_id="m-001")
    out = list_milestones(tmp_arch, show_all=True, as_json=False)
    assert "milestones: 1" in out


def test_list_json_is_parseable(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", target_date="2026-12-01", notes=None)
    out = list_milestones(tmp_arch, show_all=False, as_json=True)
    parsed = json.loads(out)
    assert parsed["milestones"][0]["id"] == "m-001"
    assert parsed["milestones"][0]["target_date"] == "2026-12-01"


def test_list_handles_missing_roadmap(tmp_arch: Path) -> None:
    out = list_milestones(tmp_arch, show_all=True, as_json=False)
    assert "milestones: 0" in out


def test_no_change_idempotent(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", target_date=None, notes=None)
    complete(tmp_arch, milestone_id="m-001")
    out = complete(tmp_arch, milestone_id="m-001")
    assert "no_change" in out
    before = (tmp_arch / "roadmap.yaml").read_bytes()
    complete(tmp_arch, milestone_id="m-001")
    after = (tmp_arch / "roadmap.yaml").read_bytes()
    assert before == after


# ---- v1 → v2 migration ----------------------------------------------------- #


def test_migration_adds_empty_features_to_each_milestone(tmp_arch: Path) -> None:
    """A schema-1 roadmap.yaml seeded directly should gain features:[] on load."""
    import textwrap

    from ova.yaml_io import dump_yaml, make_yaml

    yaml = make_yaml()
    body = textwrap.dedent(
        """\
        # ova roadmap
        # Auto-managed by ova; do not hand-edit.
        schema_version: 1
        next_id: 3
        milestones:
          - id: m-001
            title: Old one
            status: planned
            target_date: ''
            completed_date: ''
            notes: ''
          - id: m-002
            title: Old two
            status: in_progress
            target_date: ''
            completed_date: ''
            notes: 'has comment'
        """
    )
    doc = yaml.load(body)
    dump_yaml(doc, tmp_arch / "roadmap.yaml")

    out = list_milestones(tmp_arch, show_all=True, as_json=False)
    assert "m-001" in out
    assert "m-002" in out

    on_disk = load_yaml(tmp_arch / "roadmap.yaml")
    assert on_disk["schema_version"] == 2
    for entry in on_disk["milestones"]:
        assert "features" in entry
        assert list(entry["features"]) == []


# ---- add --feature --------------------------------------------------------- #


def test_add_with_pre_attached_features(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add

    feature_add(tmp_arch, title="A")
    feature_add(tmp_arch, title="B")
    out = add(tmp_arch, title="m1", target_date=None, notes=None, features=["F-001", "F-002"])
    assert "F-001" in out and "F-002" in out
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert list(doc["milestones"][0]["features"]) == ["F-001", "F-002"]


def test_add_rejects_unknown_feature(tmp_arch: Path) -> None:
    with pytest.raises(KeyError, match="unknown_feature"):
        add(tmp_arch, title="m1", target_date=None, notes=None, features=["F-999"])


# ---- attach ---------------------------------------------------------------- #


def test_attach_writes_feature_list(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach

    feature_add(tmp_arch, title="A")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert list(doc["milestones"][0]["features"]) == ["F-001"]


def test_attach_idempotent(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach

    feature_add(tmp_arch, title="A")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    out = attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    assert "no_change" in out
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert list(doc["milestones"][0]["features"]) == ["F-001"]  # not duplicated


def test_attach_rejects_unknown_feature(tmp_arch: Path) -> None:
    from ova.commands.roadmap import attach

    add(tmp_arch, title="m1", target_date=None, notes=None)
    with pytest.raises(KeyError, match="unknown_feature: F-999"):
        attach(tmp_arch, milestone_id="m-001", feature_ids=["F-999"])


def test_attach_refuses_on_done_milestone(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach

    feature_add(tmp_arch, title="A")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    complete(tmp_arch, milestone_id="m-001")
    with pytest.raises(ValueError, match="milestone_frozen"):
        attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])


def test_attach_refuses_on_cancelled_milestone(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach

    feature_add(tmp_arch, title="A")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    cancel(tmp_arch, milestone_id="m-001")
    with pytest.raises(ValueError, match="milestone_frozen"):
        attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])


# ---- detach ---------------------------------------------------------------- #


def test_detach_removes_from_list(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach, detach

    feature_add(tmp_arch, title="A")
    feature_add(tmp_arch, title="B")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001", "F-002"])
    detach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    doc = load_yaml(tmp_arch / "roadmap.yaml")
    assert list(doc["milestones"][0]["features"]) == ["F-002"]


def test_detach_loud_when_not_attached(tmp_arch: Path) -> None:
    from ova.commands.roadmap import detach

    add(tmp_arch, title="m1", target_date=None, notes=None)
    with pytest.raises(KeyError, match="not_attached: F-099"):
        detach(tmp_arch, milestone_id="m-001", feature_ids=["F-099"])


def test_detach_refuses_on_done_milestone(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach, detach

    feature_add(tmp_arch, title="A")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    complete(tmp_arch, milestone_id="m-001")
    with pytest.raises(ValueError, match="milestone_frozen"):
        detach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])


# ---- show ------------------------------------------------------------------ #


def test_show_renders_milestone_and_features(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach, show

    feature_add(tmp_arch, title="Send mail", modules=["mail"])
    add(tmp_arch, title="Mail v1", target_date=None, notes="ship by EOQ")
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    out = show(tmp_arch, milestone_id="m-001")
    assert "milestone: m-001" in out
    assert "Mail v1" in out
    assert "ship by EOQ" in out
    assert "F-001" in out
    assert "Send mail" in out


def test_show_json_emits_full_view(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach, show

    feature_add(tmp_arch, title="Send mail")
    add(tmp_arch, title="Mail v1", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001"])
    out = show(tmp_arch, milestone_id="m-001", as_json=True)
    parsed = json.loads(out)
    assert parsed["id"] == "m-001"
    assert parsed["features"][0]["id"] == "F-001"
    assert parsed["features"][0]["title"] == "Send mail"


# ---- list shows feature count ---------------------------------------------- #


def test_list_includes_feature_count_column(tmp_arch: Path) -> None:
    from ova.commands.feature import add as feature_add
    from ova.commands.roadmap import attach

    feature_add(tmp_arch, title="A")
    feature_add(tmp_arch, title="B")
    add(tmp_arch, title="m1", target_date=None, notes=None)
    attach(tmp_arch, milestone_id="m-001", feature_ids=["F-001", "F-002"])
    out = list_milestones(tmp_arch, show_all=False, as_json=False)
    assert "2 features" in out
