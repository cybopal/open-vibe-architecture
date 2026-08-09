"""Tests for ``ova set``."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from ova.commands.set_module import run as run_set
from ova.commands.sync import run as run_sync
from ova.yaml_io import load_yaml


def test_set_completion_updates_field(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    out = run_set(tmp_arch, module_id="cli/parser", completion="partial", summary=None, updated=None)
    index = load_yaml(tmp_arch / "index.yaml")
    assert index["modules"]["cli/parser"]["completion"] == "partial"
    assert "completion: partial" in out


def test_set_preserves_inline_comment_on_completion(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_set(tmp_arch, module_id="cli/parser", completion="implemented", summary=None, updated=None)

    text = (tmp_arch / "index.yaml").read_text()
    assert "completion: implemented" in text
    assert "planned | partial | implemented | diverged | deprecated" in text


def test_set_summary_updates_field(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_set(
        tmp_arch,
        module_id="cli/parser",
        completion=None,
        summary="Token stream parser",
        updated=None,
    )
    index = load_yaml(tmp_arch / "index.yaml")
    assert index["modules"]["cli/parser"]["summary"] == "Token stream parser"


def test_set_updated_today_resolves_to_iso(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_set(tmp_arch, module_id="cli/parser", completion=None, summary=None, updated="today")
    index = load_yaml(tmp_arch / "index.yaml")
    assert index["modules"]["cli/parser"]["updated"] == date.today().isoformat()


def test_set_updated_iso_date(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_set(tmp_arch, module_id="cli/parser", completion=None, summary=None, updated="2025-12-25")
    index = load_yaml(tmp_arch / "index.yaml")
    assert index["modules"]["cli/parser"]["updated"] == "2025-12-25"


def test_set_invalid_completion_raises(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(ValueError, match="must be one of"):
        run_set(tmp_arch, module_id="cli/parser", completion="bogus", summary=None, updated=None)


def test_set_invalid_date_raises(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(ValueError, match="ISO date"):
        run_set(tmp_arch, module_id="cli/parser", completion=None, summary=None, updated="not-a-date")


def test_set_unknown_module_raises_with_fix_hint(tmp_arch: Path) -> None:
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(KeyError, match="ova sync"):
        run_set(tmp_arch, module_id="cli/parser", completion="partial", summary=None, updated=None)


def test_set_no_change_when_value_matches(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    out = run_set(tmp_arch, module_id="cli/parser", completion="planned", summary=None, updated=None)
    assert "no_change" in out


def test_set_is_byte_idempotent_on_no_op(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    run_set(tmp_arch, module_id="cli/parser", completion="implemented", summary=None, updated=None)
    before = (tmp_arch / "index.yaml").read_bytes()
    run_set(tmp_arch, module_id="cli/parser", completion="implemented", summary=None, updated=None)
    after = (tmp_arch / "index.yaml").read_bytes()
    assert before == after
