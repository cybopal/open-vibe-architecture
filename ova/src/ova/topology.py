"""Markdown topology helpers: link extraction, heading anchors, slugification."""

from __future__ import annotations

import re
from pathlib import Path

_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HEADING_RE = re.compile(r"^(#+)\s+(.*?)\s*$")
_PUNCT_RE = re.compile(r"[^\w\s-]")
_SPACE_RE = re.compile(r"\s+")
_INLINE_CODE_RE = re.compile(r"(`+)(?:.+?)\1")
_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "ftp://", "ftps://", "//")


def is_external_url(target: str) -> bool:
    return target.startswith(_EXTERNAL_PREFIXES)


def split_anchor(target: str) -> tuple[str, str | None]:
    """Split ``path#anchor`` into ``(path, anchor)``; either part may be empty."""
    if "#" not in target:
        return target, None
    path, anchor = target.split("#", 1)
    return path, anchor or None


def slugify(heading: str) -> str:
    """GitHub-flavored heading slug."""
    s = heading.strip().lower()
    # Strip inline backticks before punctuation removal so `code` contributes its letters.
    s = s.replace("`", "")
    s = _PUNCT_RE.sub("", s)
    s = _SPACE_RE.sub("-", s)
    return s


def _iter_lines_excluding_code_fences(text: str):
    in_fence = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        yield line


def _mask_inline_code(line: str) -> str:
    """Replace inline backtick spans with same-length runs of underscores.

    Positions are preserved so subsequent regex matches against the masked
    line still report correct offsets. Link-shaped substrings inside an
    inline code span (e.g. ``literal `[text](target)` example``) become
    underscores and stop matching ``_LINK_RE``.
    """

    def _replace(match: re.Match[str]) -> str:
        return "_" * (match.end() - match.start())

    return _INLINE_CODE_RE.sub(_replace, line)


def extract_links(md_path: Path) -> list[tuple[str, str]]:
    """Return ``(text, target)`` pairs for every inline link outside code fences.

    Links inside inline backtick spans are skipped — those are markdown
    examples, not real cross-references.
    """
    text = md_path.read_text(encoding="utf-8")
    links: list[tuple[str, str]] = []
    for line in _iter_lines_excluding_code_fences(text):
        masked = _mask_inline_code(line)
        for match in _LINK_RE.finditer(masked):
            links.append((match.group(1), match.group(2)))
    return links


def extract_anchors(md_path: Path) -> set[str]:
    """Return slugs of all ATX headings in the file (code fences are skipped)."""
    text = md_path.read_text(encoding="utf-8")
    anchors: set[str] = set()
    for line in _iter_lines_excluding_code_fences(text):
        match = _HEADING_RE.match(line)
        if match:
            anchors.add(slugify(match.group(2)))
    return anchors
