"""Tests for ``ova audit``."""

from __future__ import annotations

from pathlib import Path

from ova.commands.audit import run as run_audit
from ova.commands.sync import run as run_sync


def test_audit_clean_when_in_sync(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    signals, _, exit_code = run_audit(tmp_arch)
    assert exit_code == 0
    assert signals == []


def test_audit_detects_drift_after_foundation_change(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    # Foundation file changes but module's foundation_seen stays at old hash.
    (tmp_arch / "tech_stack.md").write_text("# tech_stack\nupdated content\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)

    signals, current, exit_code = run_audit(tmp_arch)
    assert exit_code == 1
    matching = [s for s in signals if s.module_id == "cli/parser" and s.foundation == "tech_stack"]
    assert len(matching) == 1
    assert matching[0].confidence == "low"  # no explicit reference


def test_audit_promotes_to_high_confidence_with_explicit_reference(tmp_arch: Path, make_module) -> None:
    parser = make_module(tmp_arch, "cli/parser")
    (parser / "intent.md").write_text(
        "# parser intent\n\nFollows [tech_stack](../../tech_stack.md).\n",
        encoding="utf-8",
    )
    run_sync(tmp_arch, prune=False, dry_run=False)

    (tmp_arch / "tech_stack.md").write_text("# tech_stack\nbumped\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)

    signals, _, exit_code = run_audit(tmp_arch)
    assert exit_code == 1
    matching = [s for s in signals if s.module_id == "cli/parser" and s.foundation == "tech_stack"]
    assert len(matching) == 1
    assert matching[0].confidence == "high"
    assert "explicitly references" in matching[0].reason


def test_audit_reports_only_changed_foundation(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    (tmp_arch / "tech_stack.md").write_text("# tech_stack\nbumped\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)

    signals, _, _ = run_audit(tmp_arch)
    foundations_in_signals = {s.foundation for s in signals if s.module_id == "cli/parser"}
    assert foundations_in_signals == {"tech_stack"}


def test_audit_renders_fix_pointing_to_phase_2_commands(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)
    (tmp_arch / "tech_stack.md").write_text("# tech_stack\nbumped\n", encoding="utf-8")
    run_sync(tmp_arch, prune=False, dry_run=False)

    signals, current, _ = run_audit(tmp_arch)
    from ova.commands.audit import render

    output = render(signals, current, tmp_arch)
    assert "ova ack" in output or "ova set" in output
    assert "summary:" in output
