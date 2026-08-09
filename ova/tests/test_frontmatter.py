"""Tests for ova.frontmatter (YAML frontmatter helpers)."""

from __future__ import annotations

import textwrap
from pathlib import Path

from ova import frontmatter


def _write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_parse_text_returns_empty_when_no_frontmatter() -> None:
    fm, body = frontmatter.parse_text("# Just a heading\n\nbody\n")
    assert fm == {}
    assert body == "# Just a heading\n\nbody\n"


def test_parse_text_extracts_frontmatter_and_strips_delim() -> None:
    text = textwrap.dedent(
        """\
        ---
        module: cli/parser
        feature: F-001
        ---

        # title

        body
        """
    )
    fm, body = frontmatter.parse_text(text)
    assert fm == {"module": "cli/parser", "feature": "F-001"}
    # The frontmatter regex consumes the trailing `\n?` after the closing
    # delimiter, so body begins right at the next content line.
    assert body.startswith("\n# title") or body.startswith("# title")
    assert "body\n" in body


def test_read_missing_file_returns_empty(tmp_path: Path) -> None:
    fm, body = frontmatter.read(tmp_path / "nope.md")
    assert fm == {}
    assert body == ""


def test_rewrite_updates_existing_key(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "todo.md",
        "---\nmodule: old/mod\n---\n\n# title\n\nbody\n",
    )
    changed = frontmatter.rewrite(md, {"module": "new/mod"})
    assert changed is True
    fm, body = frontmatter.read(md)
    assert fm["module"] == "new/mod"
    assert "# title" in body
    assert "body" in body


def test_rewrite_no_change_returns_false(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "todo.md",
        "---\nmodule: same/mod\n---\n\n# title\n",
    )
    before = md.read_bytes()
    changed = frontmatter.rewrite(md, {"module": "same/mod"})
    assert changed is False
    assert md.read_bytes() == before


def test_rewrite_with_none_value_removes_key(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "todo.md",
        "---\nmodule: cli/parser\nfeature: F-001\n---\n\n# title\n",
    )
    frontmatter.rewrite(md, {"feature": None})
    fm, _ = frontmatter.read(md)
    assert "feature" not in fm
    assert fm["module"] == "cli/parser"


def test_rewrite_respects_key_order(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "todo.md",
        "---\ntype: feature\nmodule: cli/parser\n---\n\n# title\n",
    )
    frontmatter.rewrite(md, {"feature": "F-001"}, key_order=("module", "feature", "type"))
    text = md.read_text(encoding="utf-8")
    # module first, then feature, then type — regardless of original order.
    module_pos = text.index("module: cli/parser")
    feature_pos = text.index("feature: F-001")
    type_pos = text.index("type: feature")
    assert module_pos < feature_pos < type_pos


def test_rewrite_preserves_body_verbatim(tmp_path: Path) -> None:
    body = "# Title\n\nFirst paragraph.\n\n- bullet\n- bullet\n\n## Section\n\nCode `foo`.\n"
    md = _write(tmp_path, "todo.md", f"---\nmodule: x\n---\n\n{body}")
    frontmatter.rewrite(md, {"module": "y"})
    _, after_body = frontmatter.read(md)
    assert after_body.lstrip("\n") == body
