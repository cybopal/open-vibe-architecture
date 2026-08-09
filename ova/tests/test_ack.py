"""Tests for ``ova ack``."""

from __future__ import annotations

from pathlib import Path

import pytest

from ova.commands.ack import run as run_ack
from ova.commands.audit import run as run_audit
from ova.commands.sync import run as run_sync


def _bump_foundation(tmp_arch: Path, name: str) -> None:
    (tmp_arch / f"{name}.md").write_text(f"# {name}\nbumped\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)


def test_ack_single_foundation_clears_drift(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    _bump_foundation(tmp_arch, "tech_stack")

    signals_before, _, _ = run_audit(tmp_arch)
    assert signals_before  # drift detected

    out = run_ack(
        tmp_arch,
        module_id="cli/parser",
        foundations=["tech_stack"],
        ack_all=False,
    )
    assert "ack: cli/parser" in out
    assert "tech_stack:" in out

    signals_after, _, exit_code = run_audit(tmp_arch)
    assert signals_after == []
    assert exit_code == 0


def test_ack_all_bumps_every_foundation(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    _bump_foundation(tmp_arch, "tech_stack")
    _bump_foundation(tmp_arch, "coding_standards")

    out = run_ack(tmp_arch, module_id="cli/parser", foundations=None, ack_all=True)
    assert "tech_stack" in out
    assert "coding_standards" in out

    signals_after, _, exit_code = run_audit(tmp_arch)
    assert signals_after == []
    assert exit_code == 0


def test_ack_no_change_when_already_in_sync(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    out = run_ack(tmp_arch, module_id="cli/parser", foundations=["tech_stack"], ack_all=False)
    assert "no_change" in out


def test_ack_invalid_foundation_raises(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(ValueError, match="unknown foundation"):
        run_ack(tmp_arch, module_id="cli/parser", foundations=["bogus"], ack_all=False)


def test_ack_unknown_module_raises(tmp_arch: Path) -> None:
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(KeyError):
        run_ack(tmp_arch, module_id="cli/parser", foundations=["tech_stack"], ack_all=False)


def test_ack_requires_foundation_or_all(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    with pytest.raises(ValueError, match="--all"):
        run_ack(tmp_arch, module_id="cli/parser", foundations=None, ack_all=False)


def test_ack_is_byte_idempotent_on_no_op(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    _bump_foundation(tmp_arch, "tech_stack")
    run_ack(tmp_arch, module_id="cli/parser", foundations=["tech_stack"], ack_all=False)
    before = (tmp_arch / "index.yaml").read_bytes()
    run_ack(tmp_arch, module_id="cli/parser", foundations=["tech_stack"], ack_all=False)
    after = (tmp_arch / "index.yaml").read_bytes()
    assert before == after


def test_ack_promotes_to_drift_resolution_for_high_confidence_module(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "intent.md").write_text(
        "# intent\n\nFollows [tech_stack](../../tech_stack.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)
    _bump_foundation(tmp_arch, "tech_stack")

    signals_before, _, _ = run_audit(tmp_arch)
    assert any(s.confidence == "high" for s in signals_before)

    run_ack(tmp_arch, module_id="cli/parser", foundations=["tech_stack"], ack_all=False)
    signals_after, _, exit_code = run_audit(tmp_arch)
    assert signals_after == []
    assert exit_code == 0
