"""Tests for ``ova ls``."""

from __future__ import annotations

import json
from pathlib import Path

from ova.commands.ls import run as run_ls
from ova.commands.sync import run as run_sync


def test_ls_empty_arch(tmp_arch: Path) -> None:
    run_sync(tmp_arch, prune=False, dry_run=False)
    out = run_ls(tmp_arch, completion_filter=None, as_json=False)
    assert "modules: 0" in out


def test_ls_lists_synced_modules_in_text(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    make_module(tmp_arch, "cli/sync")
    run_sync(tmp_arch, prune=False, dry_run=False)

    out = run_ls(tmp_arch, completion_filter=None, as_json=False)
    assert "modules: 2" in out
    assert "cli/parser" in out
    assert "cli/sync" in out
    assert "planned" in out


def test_ls_filter_by_completion(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    make_module(tmp_arch, "cli/sync")
    run_sync(tmp_arch, prune=False, dry_run=False)

    # Mutate one entry to implemented, leave the other planned.
    index_path = tmp_arch / "index.yaml"
    text = index_path.read_text()
    text = text.replace("completion: planned", "completion: implemented", 1)
    index_path.write_text(text)

    out_planned = run_ls(tmp_arch, completion_filter="planned", as_json=False)
    out_impl = run_ls(tmp_arch, completion_filter="implemented", as_json=False)
    assert "modules: 1" in out_planned
    assert "modules: 1" in out_impl


def test_ls_json_output_is_parseable(tmp_arch: Path, make_module) -> None:
    make_module(tmp_arch, "cli/parser")
    run_sync(tmp_arch, prune=False, dry_run=False)

    out = run_ls(tmp_arch, completion_filter=None, as_json=True)
    parsed = json.loads(out)
    assert parsed["arch_root"] == str(tmp_arch)
    assert len(parsed["modules"]) == 1
    assert parsed["modules"][0]["id"] == "cli/parser"
    assert parsed["modules"][0]["completion"] == "planned"


def test_ls_handles_missing_index(tmp_arch: Path) -> None:
    out = run_ls(tmp_arch, completion_filter=None, as_json=False)
    assert "modules: 0" in out
