"""Path conventions for an arch/ tree."""

from __future__ import annotations

from pathlib import Path

ARCH_DIRNAME = "arch"
# The canonical v1.3 module file: one README.md per module (§3.0 declaration
# block + narrative + answer matrix). The legacy 4-tile (REQUIRED_SECTIONS
# below) is still recognized for back-compat but is deprecated.
MODULE_README = "README.md"
INDEX_FILENAME = "index.yaml"
TODO_FILENAME = "todo.yaml"
TODOS_DIRNAME = "todos"
ROADMAP_FILENAME = "roadmap.yaml"
FEATURES_FILENAME = "features.yaml"
FEATURES_DIRNAME = "features"
__all__ = (
    "ARCH_DIRNAME",
    "MODULE_README",
    "INDEX_FILENAME",
    "TODO_FILENAME",
    "TODOS_DIRNAME",
    "ROADMAP_FILENAME",
    "FEATURES_FILENAME",
    "FEATURES_DIRNAME",
    "REQUIRED_SECTIONS",
    "LOCAL_OPTIONAL_SECTIONS",
    "INHERITABLE_SECTIONS",
    "ALL_SECTIONS",
    "FOUNDATION_FILES",
    "REQUIRED_ROOT_FILES",
    "section_filename",
    "find_arch_root",
)

REQUIRED_SECTIONS: tuple[str, ...] = ("intent", "structure", "semantics", "physical")
LOCAL_OPTIONAL_SECTIONS: tuple[str, ...] = ("runtime",)
INHERITABLE_SECTIONS: tuple[str, ...] = ("evolution", "governance")
ALL_SECTIONS: tuple[str, ...] = REQUIRED_SECTIONS + LOCAL_OPTIONAL_SECTIONS + INHERITABLE_SECTIONS

FOUNDATION_FILES: tuple[str, ...] = ("tech_stack", "coding_standards", "evolution", "governance")
REQUIRED_ROOT_FILES: tuple[str, ...] = FOUNDATION_FILES + ("overview",)


def section_filename(section: str) -> str:
    return f"{section}.md"


def find_arch_root(start: Path) -> Path:
    current = start.resolve()
    while True:
        candidate = current / ARCH_DIRNAME
        if candidate.is_dir():
            return candidate
        if current.parent == current:
            raise FileNotFoundError(f"no {ARCH_DIRNAME}/ directory found upward from {start}")
        current = current.parent
