"""Phase 0 spike — prove ruamel.yaml round-trips index.yaml without disturbing comments or order."""

from __future__ import annotations

import shutil
from difflib import unified_diff
from pathlib import Path

from ruamel.yaml import YAML

FIXTURE = Path(__file__).parent / "fixtures" / "sample_index.yaml"


def _make_yaml() -> YAML:
    yaml = YAML(typ="rt")
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    return yaml


def test_no_op_round_trip_is_byte_identical(tmp_path: Path) -> None:
    """Reading and writing back without changes must produce a byte-identical file."""
    target = tmp_path / "index.yaml"
    shutil.copy(FIXTURE, target)

    yaml = _make_yaml()
    data = yaml.load(target.read_text())

    out_path = tmp_path / "index_roundtrip.yaml"
    with out_path.open("w") as handle:
        yaml.dump(data, handle)

    original = target.read_text()
    roundtrip = out_path.read_text()
    assert original == roundtrip, "no-op round-trip changed the file:\n" + "\n".join(
        unified_diff(original.splitlines(), roundtrip.splitlines(), lineterm="")
    )


def test_round_trip_preserves_comments(tmp_path: Path) -> None:
    """All header, block, and inline comments must survive a load → dump cycle."""
    target = tmp_path / "index.yaml"
    shutil.copy(FIXTURE, target)

    yaml = _make_yaml()
    data = yaml.load(target.read_text())

    out_path = tmp_path / "index_roundtrip.yaml"
    with out_path.open("w") as handle:
        yaml.dump(data, handle)

    output = out_path.read_text()
    for expected_comment in (
        "# ova architecture index",
        "# Auto-managed by ova; do not hand-edit.",
        "# Hash of each foundation file at the time of last sync.",
        "# Modules registered in this arch/ tree.",
        "# planned | partial | implemented | diverged | deprecated",
    ):
        assert expected_comment in output, f"missing comment: {expected_comment!r}"


def test_round_trip_preserves_module_key_order(tmp_path: Path) -> None:
    """Module insertion order must be preserved (cli/parser before cli/sync)."""
    yaml = _make_yaml()
    data = yaml.load(FIXTURE.read_text())
    assert list(data["modules"].keys()) == ["cli/parser", "cli/sync"]


def test_targeted_mutation_only_changes_the_target_line(tmp_path: Path) -> None:
    """Changing a single nested field must touch exactly one logical line in the diff."""
    target = tmp_path / "index.yaml"
    shutil.copy(FIXTURE, target)

    yaml = _make_yaml()
    data = yaml.load(target.read_text())
    data["modules"]["cli/parser"]["completion"] = "partial"

    out_path = tmp_path / "index_mutated.yaml"
    with out_path.open("w") as handle:
        yaml.dump(data, handle)

    original_lines = target.read_text().splitlines()
    mutated_lines = out_path.read_text().splitlines()

    changed = [
        line
        for line in unified_diff(original_lines, mutated_lines, lineterm="", n=0)
        if not line.startswith(("---", "+++", "@@"))
    ]
    assert len(changed) == 2, "expected exactly one removed + one added line, got:\n" + "\n".join(changed)
    removed, added = changed
    assert removed.startswith("-") and "completion: planned" in removed
    assert added.startswith("+") and "completion: partial" in added
    assert "planned | partial | implemented | diverged | deprecated" in added, (
        "inline comment must remain attached to the mutated line"
    )
