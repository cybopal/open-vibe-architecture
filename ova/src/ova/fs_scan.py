"""Walk an arch/ tree to discover module folders."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ova.paths import ALL_SECTIONS, MODULE_README, section_filename


@dataclass(frozen=True)
class ModuleScan:
    """A module discovered on disk under arch/."""

    id: str
    """Forward-slash relative path under arch/, e.g. ``cli/parser``."""

    path: Path
    """Absolute path to the module folder."""

    sections: tuple[str, ...]
    """Section names whose md file exists in this folder, in canonical order.

    A canonical v1.3 module (single ``README.md``) has no section files, so
    this is empty; check ``has_readme`` to tell a v1.3 module apart from a
    namespace folder."""

    has_subfolders: bool

    has_readme: bool = False
    """True when the folder has a ``README.md`` — the canonical v1.3 module file."""


def scan_modules(arch_root: Path) -> list[ModuleScan]:
    """Return every folder under ``arch_root`` that is a module.

    A folder is a module if it has a ``README.md`` (canonical v1.3) **or** at
    least one legacy section md (``intent.md`` etc.). Folders with neither (pure
    namespaces holding only subfolders) are skipped; their children are still
    discovered by the recursive walk.
    """
    if not arch_root.is_dir():
        raise FileNotFoundError(f"arch root does not exist: {arch_root}")

    modules: list[ModuleScan] = []
    for entry in sorted(arch_root.rglob("*")):
        if not entry.is_dir():
            continue
        has_readme = (entry / MODULE_README).is_file()
        sections = tuple(s for s in ALL_SECTIONS if (entry / section_filename(s)).is_file())
        if not has_readme and not sections:
            continue
        rel = entry.relative_to(arch_root)
        module_id = rel.as_posix()
        has_subfolders = any(child.is_dir() for child in entry.iterdir())
        modules.append(
            ModuleScan(
                id=module_id,
                path=entry,
                sections=sections,
                has_subfolders=has_subfolders,
                has_readme=has_readme,
            )
        )
    return modules
