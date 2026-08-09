"""Tests for ``ova feature`` (feature CRUD with md+yaml split, status from tick count)."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from ova.commands.feature import (
    _count_ticks,
    _derive_status,
    _extract_acceptance_block,
    add,
    list_features,
    show,
)
from ova.yaml_io import load_yaml, make_yaml

# ---- helpers --------------------------------------------------------------- #


def _read_md(arch_root: Path, feature_id: str) -> str:
    return (arch_root / "features" / f"{feature_id}.md").read_text(encoding="utf-8")


def _frontmatter(arch_root: Path, feature_id: str) -> dict[str, list[str]]:
    text = _read_md(arch_root, feature_id)
    assert text.startswith("---\n"), "feature md must open with yaml frontmatter"
    end = text.index("\n---\n", 4)
    yaml = make_yaml()
    raw = yaml.load(text[4:end]) or {}
    return {k: list(v or []) for k, v in raw.items()}


# ---- add ------------------------------------------------------------------- #


def test_add_creates_yaml_entry_and_md_file(tmp_arch: Path) -> None:
    out = add(tmp_arch, title="Wire flag rollout", modules=["ova/cli"], tags=["rollout", "config"])

    assert "F-001" in out
    assert "features/F-001.md" in out

    doc = load_yaml(tmp_arch / "features.yaml")
    assert doc["schema_version"] == 1
    assert doc["next_id"] == 2
    entry = doc["features"][0]
    assert entry["id"] == "F-001"
    assert entry["path"] == "features/F-001.md"

    md = _read_md(tmp_arch, "F-001")
    assert "# Wire flag rollout\n" in md
    assert "## Description" in md
    assert "## Acceptance" in md
    assert "## Execution log" in md

    fm = _frontmatter(tmp_arch, "F-001")
    assert fm["modules"] == ["ova/cli"]
    assert fm["tags"] == ["rollout", "config"]


def test_add_writes_description_into_body(tmp_arch: Path) -> None:
    add(tmp_arch, title="x", description="When user clicks Send, message is queued.")
    md = _read_md(tmp_arch, "F-001")
    assert "When user clicks Send, message is queued." in md


def test_add_rejects_empty_title(tmp_arch: Path) -> None:
    with pytest.raises(ValueError):
        add(tmp_arch, title="   ")


def test_add_assigns_sequential_ids(tmp_arch: Path) -> None:
    add(tmp_arch, title="a")
    add(tmp_arch, title="b")
    add(tmp_arch, title="c")
    doc = load_yaml(tmp_arch / "features.yaml")
    assert [e["id"] for e in doc["features"]] == ["F-001", "F-002", "F-003"]
    assert doc["next_id"] == 4


# ---- status derivation ----------------------------------------------------- #


def test_derive_status_unspecified_when_no_acceptance() -> None:
    body = "# title\n\n## Description\n\nhi\n"
    assert _derive_status(body) == "unspecified"


def test_derive_status_unspecified_when_acceptance_empty() -> None:
    body = "# title\n\n## Acceptance\n\n## Execution log\n"
    assert _derive_status(body) == "unspecified"


def test_derive_status_unverified_when_zero_ticked() -> None:
    body = "# t\n\n## Acceptance\n\n- [ ] one\n- [ ] two\n"
    assert _derive_status(body) == "unverified"


def test_derive_status_partial_when_some_ticked() -> None:
    body = "# t\n\n## Acceptance\n\n- [x] one\n- [ ] two\n"
    assert _derive_status(body) == "partial"


def test_derive_status_verified_when_all_ticked() -> None:
    body = "# t\n\n## Acceptance\n\n- [x] one\n- [x] two\n"
    assert _derive_status(body) == "verified"


def test_count_ticks_handles_capital_x() -> None:
    block = "- [X] one\n- [x] two\n- [ ] three\n"
    assert _count_ticks(block) == (2, 3)


def test_extract_acceptance_block_stops_at_next_h2() -> None:
    body = textwrap.dedent(
        """\
        # title

        ## Acceptance

        - [ ] only this counts

        ## Execution log

        - [x] this should not count toward acceptance
        """
    )
    block = _extract_acceptance_block(body)
    assert block is not None
    ticked, total = _count_ticks(block)
    assert (ticked, total) == (0, 1)


# ---- show ------------------------------------------------------------------ #


def test_show_renders_status_summary(tmp_arch: Path) -> None:
    add(tmp_arch, title="x", modules=["ova/cli"])
    out = show(tmp_arch, feature_id="F-001")
    assert "feature: F-001" in out
    assert "status: unverified (0/1 ticked)" in out
    assert "modules: ova/cli" in out


def test_show_json_emits_view_dataclass(tmp_arch: Path) -> None:
    add(tmp_arch, title="x", modules=["ova/cli"], tags=["rollout"])
    out = show(tmp_arch, feature_id="F-001", as_json=True)
    parsed = json.loads(out)
    assert parsed["id"] == "F-001"
    assert parsed["title"] == "x"
    assert parsed["modules"] == ["ova/cli"]
    assert parsed["tags"] == ["rollout"]
    assert parsed["status"] == "unverified"


def test_show_unknown_id_raises_keyerror(tmp_arch: Path) -> None:
    with pytest.raises(KeyError):
        show(tmp_arch, feature_id="F-999")


# ---- list ------------------------------------------------------------------ #


def test_list_emits_table(tmp_arch: Path) -> None:
    add(tmp_arch, title="One", modules=["ova/cli"])
    add(tmp_arch, title="Two", modules=["ova/io"], tags=["perf"])
    out = list_features(tmp_arch)
    assert "features: 2" in out
    assert "F-001" in out
    assert "F-002" in out
    assert "perf" in out


def test_list_filters_by_module(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", modules=["ova/cli"])
    add(tmp_arch, title="B", modules=["ova/io"])
    out = list_features(tmp_arch, module_filter="ova/cli")
    assert "F-001" in out
    assert "F-002" not in out
    assert "filter: module=ova/cli" in out


def test_list_filters_by_tag(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", tags=["perf"])
    add(tmp_arch, title="B", tags=["security"])
    out = list_features(tmp_arch, tag_filter="perf")
    assert "F-001" in out
    assert "F-002" not in out


def test_list_filters_by_status(tmp_arch: Path) -> None:
    add(tmp_arch, title="A")
    md = tmp_arch / "features" / "F-001.md"
    md.write_text(md.read_text().replace("- [ ] (TODO", "- [x] (done"), encoding="utf-8")
    out_verified = list_features(tmp_arch, status_filter="verified")
    out_unverified = list_features(tmp_arch, status_filter="unverified")
    assert "F-001" in out_verified
    assert "F-001" not in out_unverified


def test_list_rejects_invalid_status(tmp_arch: Path) -> None:
    with pytest.raises(ValueError, match="invalid --status"):
        list_features(tmp_arch, status_filter="bogus")


def test_list_json_includes_full_view(tmp_arch: Path) -> None:
    add(tmp_arch, title="A", modules=["ova/cli"], tags=["x"])
    out = list_features(tmp_arch, as_json=True)
    parsed = json.loads(out)
    assert parsed["features"][0]["id"] == "F-001"
    assert parsed["features"][0]["modules"] == ["ova/cli"]
    assert parsed["features"][0]["tags"] == ["x"]


def test_list_handles_missing_yaml(tmp_arch: Path) -> None:
    out = list_features(tmp_arch)
    assert "features: 0" in out


# ---- --milestone sugar ----------------------------------------------------- #


def test_add_with_milestone_attaches_in_one_step(tmp_arch: Path) -> None:
    from ova.commands.roadmap import add as roadmap_add
    from ova.yaml_io import load_yaml

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    out = add(tmp_arch, title="x", milestone="m-001")
    assert "m-001 (attached)" in out
    rdoc = load_yaml(tmp_arch / "roadmap.yaml")
    assert list(rdoc["milestones"][0]["features"]) == ["F-001"]


def test_add_with_unknown_milestone_raises(tmp_arch: Path) -> None:
    with pytest.raises(KeyError, match="milestone .* not found"):
        add(tmp_arch, title="x", milestone="m-999")


def test_add_with_frozen_milestone_raises(tmp_arch: Path) -> None:
    from ova.commands.roadmap import add as roadmap_add
    from ova.commands.roadmap import complete

    roadmap_add(tmp_arch, title="m1", target_date=None, notes=None)
    complete(tmp_arch, milestone_id="m-001")
    with pytest.raises(ValueError, match="milestone_frozen"):
        add(tmp_arch, title="x", milestone="m-001")
