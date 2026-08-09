"""Tests for ova.topology link / anchor extraction."""

from __future__ import annotations

import textwrap
from pathlib import Path

from ova.topology import (
    extract_anchors,
    extract_links,
    is_external_url,
    slugify,
    split_anchor,
)


def _write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_is_external_url_recognizes_known_prefixes() -> None:
    assert is_external_url("http://example.com")
    assert is_external_url("https://example.com")
    assert is_external_url("mailto:a@b.c")
    assert is_external_url("//cdn.example.com")
    assert not is_external_url("./foo.md")
    assert not is_external_url("../bar/baz.md")
    assert not is_external_url("file://local")


def test_split_anchor_handles_all_shapes() -> None:
    assert split_anchor("foo.md#sec") == ("foo.md", "sec")
    assert split_anchor("foo.md") == ("foo.md", None)
    assert split_anchor("#sec") == ("", "sec")
    assert split_anchor("foo.md#") == ("foo.md", None)


def test_slugify_strips_punct_and_collapses_whitespace() -> None:
    assert slugify("Hello World") == "hello-world"
    assert slugify("Section 1: Intro!") == "section-1-intro"
    assert slugify("`code` example") == "code-example"
    assert slugify("Phase 5 — Cleanup + Release") == "phase-5-cleanup-release"


def test_extract_links_basic(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "a.md",
        "See [target](../b/intent.md) and [other](#section).\n",
    )
    assert extract_links(md) == [
        ("target", "../b/intent.md"),
        ("other", "#section"),
    ]


def test_extract_links_handles_titled_links(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "a.md",
        'See [titled](path.md "title text") and [bare](other.md).\n',
    )
    targets = [t for _, t in extract_links(md)]
    assert targets == ["path.md", "other.md"]


def test_extract_links_multiple_per_line(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "a.md",
        "[a](one.md) and [b](two.md) and [c](three.md)\n",
    )
    targets = [t for _, t in extract_links(md)]
    assert targets == ["one.md", "two.md", "three.md"]


def test_extract_links_skips_fenced_code(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "a.md",
        textwrap.dedent(
            """\
            Real [link](real.md).
            ```
            Fake [bogus](bogus.md)
            ```
            Outside [again](again.md).
            """
        ),
    )
    targets = [t for _, t in extract_links(md)]
    assert "real.md" in targets
    assert "again.md" in targets
    assert "bogus.md" not in targets


def test_extract_links_skips_inline_backtick_spans(tmp_path: Path) -> None:
    """Regression: literal markdown examples inside backticks are not links."""
    md = _write(
        tmp_path,
        "a.md",
        "Inline `[text](target)` is just an example.\n"
        "Real [pointer](real.md) follows.\n"
        "Double backticks: ``[also](escaped)`` should also skip.\n",
    )
    targets = [t for _, t in extract_links(md)]
    assert targets == ["real.md"]


def test_extract_anchors_returns_heading_slugs(tmp_path: Path) -> None:
    md = _write(
        tmp_path,
        "a.md",
        textwrap.dedent(
            """\
            # Top

            ## Sub Section

            ```
            ## Not A Heading
            ```
            ### `code` Heading
            """
        ),
    )
    anchors = extract_anchors(md)
    assert "top" in anchors
    assert "sub-section" in anchors
    assert "code-heading" in anchors
    assert "not-a-heading" not in anchors
