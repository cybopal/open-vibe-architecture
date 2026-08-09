"""ova feature — manage feature-level work units in arch/features/.

Features are work units bigger than a todo and smaller than a milestone.
Each feature has a description, an acceptance checklist (free-form text
the agent ticks as criteria are met — ova does NOT parse, run, or
interpret the checklist; it only counts ticks), and an execution log
appended to as work happens.

State split (per coding_standards.md "yaml is the index, md is the
content"):

- ``arch/features.yaml`` — ova-managed index. Per feature: id, path,
  created. State (status) is derived on read from acceptance ticks
  in the md.
- ``arch/features/<id>.md`` — agent-written content. YAML frontmatter
  (modules: list, tags: list), H1 title, ## Description,
  ## Acceptance checklist, ## Execution log (append-only).

acceptance is intentionally free text. A bullet can describe a unit
test, an integration scenario, manual joint-debug procedure, a
benchmark threshold — whatever the agent decides constitutes "done"
for this feature. ova reads no further than `[ ]` vs `[x]`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from ova import frontmatter
from ova.migrations import load_features
from ova.paths import FEATURES_DIRNAME, FEATURES_FILENAME
from ova.yaml_io import dump_yaml

SCHEMA_VERSION = 1
FEATURE_FRONTMATTER_KEYS = ("modules", "tags")
VALID_STATUSES = ("unspecified", "unverified", "partial", "verified")

# Schema migrations for arch/features.yaml. Empty today: schema-1 since
# inception.
MIGRATORS: dict[int, Callable[[CommentedMap, Path], CommentedMap]] = {}

_H1_RE = re.compile(r"^#\s+(.*?)\s*$", re.MULTILINE)
_ACCEPTANCE_HEADING_RE = re.compile(r"^##\s+Acceptance\s*$", re.MULTILINE | re.IGNORECASE)
_NEXT_HEADING_RE = re.compile(r"^##\s+\S", re.MULTILINE)
_TICK_RE = re.compile(r"^\s*-\s*\[(?P<state>[ xX])\]", re.MULTILINE)


# ---- yaml index ------------------------------------------------------------- #


def _empty_doc() -> CommentedMap:
    doc = CommentedMap()
    doc["schema_version"] = SCHEMA_VERSION
    doc["next_id"] = 1
    doc["features"] = CommentedSeq()
    doc.yaml_set_start_comment("ova features index\nAuto-managed by ova; do not hand-edit.\n")
    return doc


def _load_doc(arch_root: Path) -> CommentedMap:
    return load_features(arch_root)


def _save_doc(doc: CommentedMap, arch_root: Path) -> None:
    dump_yaml(doc, arch_root / FEATURES_FILENAME)


def _next_id(doc: CommentedMap) -> str:
    n = int(doc.get("next_id", 1))
    doc["next_id"] = n + 1
    return f"F-{n:03d}"


def _find_feature(doc: CommentedMap, feature_id: str) -> CommentedMap:
    for entry in doc.get("features") or []:
        if entry.get("id") == feature_id:
            return entry
    raise KeyError(f"feature {feature_id!r} not found in features.yaml")


def _feature_md_path(arch_root: Path, entry: CommentedMap) -> Path:
    rel = str(entry.get("path") or f"{FEATURES_DIRNAME}/{entry['id']}.md")
    return arch_root / rel


# ---- md helpers ------------------------------------------------------------- #


def _extract_h1(body: str) -> str:
    match = _H1_RE.search(body)
    return match.group(1).strip() if match else ""


def _extract_acceptance_block(body: str) -> str | None:
    """Return the body of `## Acceptance` section or None when absent."""
    start = _ACCEPTANCE_HEADING_RE.search(body)
    if start is None:
        return None
    after = body[start.end() :]
    next_heading = _NEXT_HEADING_RE.search(after)
    return after if next_heading is None else after[: next_heading.start()]


def _count_ticks(acceptance_block: str) -> tuple[int, int]:
    """Return (ticked, total) for `- [ ]` / `- [x]` bullets."""
    ticked = 0
    total = 0
    for match in _TICK_RE.finditer(acceptance_block):
        total += 1
        if match.group("state").lower() == "x":
            ticked += 1
    return ticked, total


def _derive_status(body: str) -> str:
    """Status from acceptance tick state. See VALID_STATUSES."""
    block = _extract_acceptance_block(body)
    if block is None:
        return "unspecified"
    ticked, total = _count_ticks(block)
    if total == 0:
        return "unspecified"
    if ticked == 0:
        return "unverified"
    if ticked == total:
        return "verified"
    return "partial"


def _build_feature_md(
    *,
    title: str,
    modules: list[str],
    tags: list[str],
    description: str | None,
) -> str:
    fm_lines = ["---"]
    if modules:
        fm_lines.append("modules:")
        for m in modules:
            fm_lines.append(f"  - {m}")
    if tags:
        fm_lines.append("tags:")
        for t in tags:
            fm_lines.append(f"  - {t}")
    fm_lines.append("---")
    fm_block = "\n".join(fm_lines)
    desc_block = (description.strip() + "\n") if (description and description.strip()) else ""
    return (
        f"{fm_block}\n"
        f"\n"
        f"# {title}\n"
        f"\n"
        f"## Description\n"
        f"\n"
        f"{desc_block}"
        f"\n"
        f"## Acceptance\n"
        f"\n"
        f"- [ ] (TODO: define what done looks like; free text, ova only counts ticks)\n"
        f"\n"
        f"## Execution log\n"
        f"\n"
    )


# ---- view dto --------------------------------------------------------------- #


@dataclass(frozen=True)
class FeatureView:
    id: str
    path: str
    title: str
    status: str
    ticked: int
    total: int
    modules: list[str]
    tags: list[str]
    created: str


def _to_view(arch_root: Path, entry: CommentedMap) -> FeatureView:
    md_path = _feature_md_path(arch_root, entry)
    fm: dict[str, Any] = {}
    body = ""
    if md_path.is_file():
        fm, body = frontmatter.read(md_path)
    title = _extract_h1(body)
    block = _extract_acceptance_block(body)
    ticked, total = _count_ticks(block) if block is not None else (0, 0)
    status = _derive_status(body)
    return FeatureView(
        id=str(entry.get("id", "")),
        path=str(entry.get("path", "")),
        title=title,
        status=status,
        ticked=ticked,
        total=total,
        modules=[str(x) for x in (fm.get("modules") or [])],
        tags=[str(x) for x in (fm.get("tags") or [])],
        created=str(entry.get("created", "")),
    )


# ---- commands --------------------------------------------------------------- #


def add(
    arch_root: Path,
    *,
    title: str,
    modules: list[str] | None = None,
    tags: list[str] | None = None,
    description: str | None = None,
    milestone: str | None = None,
) -> str:
    if not title.strip():
        raise ValueError("title must not be empty")
    modules = modules or []
    tags = tags or []
    doc = _load_doc(arch_root)
    feature_id = _next_id(doc)
    md_rel = f"{FEATURES_DIRNAME}/{feature_id}.md"
    md_path = arch_root / md_rel
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(
        _build_feature_md(title=title, modules=modules, tags=tags, description=description),
        encoding="utf-8",
    )

    entry = CommentedMap()
    entry["id"] = feature_id
    entry["path"] = md_rel
    entry["created"] = date.today().isoformat()
    doc["features"].append(entry)
    _save_doc(doc, arch_root)

    lines = [
        f"feature_added: {feature_id}",
        f"  path: {md_rel}",
        f"  title: {title}",
    ]
    if modules:
        lines.append(f"  modules: {', '.join(modules)}")
    if tags:
        lines.append(f"  tags: {', '.join(tags)}")
    if milestone:
        # Sugar: attach to the given milestone in the same call. Errors from
        # roadmap.attach (unknown milestone, frozen status) propagate up.
        from ova.commands import roadmap as roadmap_cmd

        roadmap_cmd.attach(arch_root, milestone_id=milestone, feature_ids=[feature_id])
        lines.append(f"  milestone: {milestone} (attached)")
    lines.append(f"hint: edit {md_rel} to fill in ## Description and ## Acceptance bullets")
    return "\n".join(lines)


def show(arch_root: Path, *, feature_id: str, as_json: bool = False) -> str:
    doc = _load_doc(arch_root)
    entry = _find_feature(doc, feature_id)
    view = _to_view(arch_root, entry)
    if as_json:
        return json.dumps(asdict(view), indent=2)
    md_path = _feature_md_path(arch_root, entry)
    body = md_path.read_text(encoding="utf-8") if md_path.is_file() else "(md missing)\n"
    return (
        f"feature: {view.id}\n"
        f"path: {view.path}\n"
        f"title: {view.title}\n"
        f"status: {view.status} ({view.ticked}/{view.total} ticked)\n"
        f"modules: {', '.join(view.modules) or '(none)'}\n"
        f"tags: {', '.join(view.tags) or '(none)'}\n"
        f"created: {view.created}\n"
        f"---\n{body}"
    )


def list_features(
    arch_root: Path,
    *,
    status_filter: str | None = None,
    module_filter: str | None = None,
    tag_filter: str | None = None,
    as_json: bool = False,
) -> str:
    doc = _load_doc(arch_root)
    views = [_to_view(arch_root, entry) for entry in (doc.get("features") or [])]

    if status_filter:
        if status_filter not in VALID_STATUSES:
            raise ValueError(f"invalid --status {status_filter!r}; valid: {', '.join(VALID_STATUSES)}")
        views = [v for v in views if v.status == status_filter]
    if module_filter:
        views = [v for v in views if module_filter in v.modules]
    if tag_filter:
        views = [v for v in views if tag_filter in v.tags]

    if as_json:
        return json.dumps(
            {"arch_root": str(arch_root), "features": [asdict(v) for v in views]},
            indent=2,
        )

    filters = []
    if status_filter:
        filters.append(f"status={status_filter}")
    if module_filter:
        filters.append(f"module={module_filter}")
    if tag_filter:
        filters.append(f"tag={tag_filter}")
    header = f"features: {len(views)}"
    if filters:
        header += f" (filter: {', '.join(filters)})"
    lines: list[str] = [f"arch_root: {arch_root}", header]
    if not views:
        return "\n".join(lines)
    id_w = max(len(v.id) for v in views)
    status_w = max(len(v.status) for v in views)
    lines.append("")
    for v in views:
        progress = f"{v.ticked}/{v.total}" if v.total else "—"
        line = f"{v.id.ljust(id_w)}  {v.status.ljust(status_w)}  {progress.rjust(5)}  {v.title}"
        lines.append(line)
        if v.modules:
            lines.append(f"  {' ' * (id_w + 2)}modules: {', '.join(v.modules)}")
        if v.tags:
            lines.append(f"  {' ' * (id_w + 2)}tags: {', '.join(v.tags)}")
    return "\n".join(lines)
