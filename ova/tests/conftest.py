"""Shared fixtures for ova tests."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

DEFAULT_SECTIONS = ("intent", "structure", "semantics", "physical")


@pytest.fixture
def tmp_arch(tmp_path: Path) -> Path:
    """Create a minimal arch/ tree with all required root files; return its path."""
    arch = tmp_path / "arch"
    arch.mkdir()
    for stem in ("overview", "tech_stack", "coding_standards", "evolution", "governance"):
        (arch / f"{stem}.md").write_text(f"# {stem}\n", encoding="utf-8")
    return arch


@pytest.fixture
def make_module() -> Callable[..., Path]:
    """Factory that creates ``arch/<mod_id>/`` with the given section md files."""

    def _make(
        arch_root: Path,
        mod_id: str,
        sections: Iterable[str] = DEFAULT_SECTIONS,
    ) -> Path:
        folder = arch_root / mod_id
        folder.mkdir(parents=True, exist_ok=True)
        for sec in sections:
            (folder / f"{sec}.md").write_text(f"# {mod_id} — {sec}\n", encoding="utf-8")
        return folder

    return _make
