"""ova board — render a markdown / json board of milestones, features, todos.

Pure render: reads ``arch/index.yaml``, ``arch/roadmap.yaml``,
``arch/features.yaml``, ``arch/todo.yaml`` plus each entity's md to
derive titles / status, and emits a textual view. Doesn't decide
anything about your project; it just shows what's already there.

Multi-perspective: ``--by milestone | feature | tag | module | status``
picks the grouping. ``--flat`` lists everything ungrouped. ``--json``
emits a structured snapshot suitable for downstream tools (Linear /
GitHub Projects bridges, etc.).
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from ova.commands import feature as feature_cmd
from ova.commands import roadmap as roadmap_cmd
from ova.commands import todo as todo_cmd

VALID_BY = ("milestone", "feature", "tag", "module", "status", "flat")


# ---- snapshot dto ---------------------------------------------------------- #


@dataclass(frozen=True)
class Snapshot:
    milestones: list[dict]
    features: list[dict]
    todos: list[dict]


def _gather(arch_root: Path) -> Snapshot:
    """Read all four state files into a single dict-shaped snapshot."""
    roadmap_doc = roadmap_cmd._load_doc(arch_root)
    milestones = [
        {
            "id": str(e.get("id", "")),
            "title": str(e.get("title", "")),
            "status": str(e.get("status", "")),
            "target_date": str(e.get("target_date", "")),
            "feature_ids": [str(x) for x in (e.get("features") or [])],
        }
        for e in (roadmap_doc.get("milestones") or [])
    ]

    features_doc = feature_cmd._load_doc(arch_root)
    features = []
    for entry in features_doc.get("features") or []:
        view = feature_cmd._to_view(arch_root, entry)
        features.append(
            {
                "id": view.id,
                "title": view.title,
                "status": view.status,
                "ticked": view.ticked,
                "total": view.total,
                "modules": view.modules,
                "tags": view.tags,
            }
        )

    todo_doc = todo_cmd._load_doc(arch_root)
    todos = []
    for entry in todo_doc.get("todos") or []:
        view = todo_cmd._to_view(arch_root, entry)
        todos.append(
            {
                "id": view.id,
                "title": view.title,
                "status": view.status,
                "module": view.module,
                "feature": view.feature,
                "type": view.type,
                "linked_mr": view.linked_mr,
            }
        )

    return Snapshot(milestones=milestones, features=features, todos=todos)


# ---- renderers per --by mode ----------------------------------------------- #


def _line(prefix: str, title: str, suffix: str = "") -> str:
    return f"{prefix} {title}{(' — ' + suffix) if suffix else ''}"


def _feature_label(f: dict) -> str:
    progress = f"{f['ticked']}/{f['total']}" if f["total"] else "—"
    bits = [f["status"], f"{progress}"]
    if f["tags"]:
        bits.append(f"tags={','.join(f['tags'])}")
    return f"({', '.join(bits)})"


def _todo_label(t: dict) -> str:
    bits = [t["status"]]
    if t["type"]:
        bits.append(t["type"])
    if t["linked_mr"]:
        bits.append("mr")
    return f"({', '.join(bits)})"


def _render_by_milestone(snap: Snapshot) -> str:
    """Per-milestone block lists ONLY that milestone's attached features.

    Trailing block lists features that no milestone references. Todos group
    under their feature (unchanged); a final block lists todos with no feature.
    """
    lines: list[str] = []
    feature_by_id = {f["id"]: f for f in snap.features}
    todo_by_feature: defaultdict[str, list[dict]] = defaultdict(list)
    for t in snap.todos:
        todo_by_feature[t["feature"] or "(no feature)"].append(t)

    referenced: set[str] = set()
    for m in snap.milestones:
        lines.append(f"# milestone {m['id']} — {m['title']}  ({m['status']})")
        attached = m["feature_ids"]
        if not attached:
            lines.append("  (no features attached)")
        for fid in attached:
            referenced.add(fid)
            f = feature_by_id.get(fid)
            if f is None:
                lines.append(f"  ! {fid}  (DANGLING — not in features.yaml)")
                continue
            lines.append(f"  ## feature {f['id']} — {f['title']} {_feature_label(f)}")
            for t in todo_by_feature.get(fid, []):
                lines.append(f"    - todo {t['id']} — {t['title']} {_todo_label(t)}")
        lines.append("")

    unaffiliated = [f for f in snap.features if f["id"] not in referenced]
    if unaffiliated:
        lines.append("# features without a milestone")
        for f in unaffiliated:
            lines.append(f"  ## feature {f['id']} — {f['title']} {_feature_label(f)}")
            for t in todo_by_feature.get(f["id"], []):
                lines.append(f"    - todo {t['id']} — {t['title']} {_todo_label(t)}")
        lines.append("")

    orphan_todos = todo_by_feature.get("(no feature)", [])
    if orphan_todos:
        lines.append("# todos without a feature")
        for t in orphan_todos:
            lines.append(f"  - todo {t['id']} — {t['title']} {_todo_label(t)}")

    return "\n".join(lines).rstrip() + "\n"


def _render_by_feature(snap: Snapshot) -> str:
    lines: list[str] = []
    todo_by_feature: defaultdict[str, list[dict]] = defaultdict(list)
    for t in snap.todos:
        todo_by_feature[t["feature"] or "(no feature)"].append(t)
    for f in snap.features:
        lines.append(f"# feature {f['id']} — {f['title']} {_feature_label(f)}")
        if f["modules"]:
            lines.append(f"  modules: {', '.join(f['modules'])}")
        for t in todo_by_feature.get(f["id"], []):
            lines.append(f"  - todo {t['id']} — {t['title']} {_todo_label(t)}")
        lines.append("")
    orphans = todo_by_feature.get("(no feature)", [])
    if orphans:
        lines.append("# todos without a feature")
        for t in orphans:
            lines.append(f"  - todo {t['id']} — {t['title']} {_todo_label(t)}")
    return "\n".join(lines).rstrip() + "\n"


def _render_by_tag(snap: Snapshot) -> str:
    by_tag: defaultdict[str, list[dict]] = defaultdict(list)
    for f in snap.features:
        for tag in f["tags"] or ["(no tag)"]:
            by_tag[tag].append(f)
    lines: list[str] = []
    for tag in sorted(by_tag.keys()):
        lines.append(f"# tag: {tag}")
        for f in by_tag[tag]:
            lines.append(f"  - feature {f['id']} — {f['title']} {_feature_label(f)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_by_module(snap: Snapshot) -> str:
    by_module_features: defaultdict[str, list[dict]] = defaultdict(list)
    for f in snap.features:
        for mod in f["modules"] or ["(no module)"]:
            by_module_features[mod].append(f)
    by_module_todos: defaultdict[str, list[dict]] = defaultdict(list)
    for t in snap.todos:
        by_module_todos[t["module"] or "(no module)"].append(t)
    all_modules = sorted(set(by_module_features.keys()) | set(by_module_todos.keys()))
    lines: list[str] = []
    for mod in all_modules:
        lines.append(f"# module: {mod}")
        for f in by_module_features.get(mod, []):
            lines.append(f"  feature {f['id']} — {f['title']} {_feature_label(f)}")
        for t in by_module_todos.get(mod, []):
            lines.append(f"  - todo {t['id']} — {t['title']} {_todo_label(t)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_by_status(snap: Snapshot) -> str:
    feat_buckets: defaultdict[str, list[dict]] = defaultdict(list)
    for f in snap.features:
        feat_buckets[f["status"]].append(f)
    todo_buckets: defaultdict[str, list[dict]] = defaultdict(list)
    for t in snap.todos:
        todo_buckets[t["status"]].append(t)
    lines: list[str] = []
    for status in feature_cmd.VALID_STATUSES:
        items = feat_buckets.get(status, [])
        if not items:
            continue
        lines.append(f"# features [{status}]")
        for f in items:
            lines.append(f"  feature {f['id']} — {f['title']} {_feature_label(f)}")
        lines.append("")
    for status in ("open", "done", "abandoned"):
        items = todo_buckets.get(status, [])
        if not items:
            continue
        lines.append(f"# todos [{status}]")
        for t in items:
            lines.append(f"  - todo {t['id']} — {t['title']} {_todo_label(t)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_flat(snap: Snapshot) -> str:
    lines: list[str] = []
    for m in snap.milestones:
        lines.append(f"milestone {m['id']}  {m['status']}  {m['title']}")
    for f in snap.features:
        lines.append(f"feature  {f['id']}  {f['status']}  {f['title']}")
    for t in snap.todos:
        lines.append(f"todo     {t['id']}  {t['status']}  {t['title']}")
    return "\n".join(lines).rstrip() + "\n"


_RENDERERS = {
    "milestone": _render_by_milestone,
    "feature": _render_by_feature,
    "tag": _render_by_tag,
    "module": _render_by_module,
    "status": _render_by_status,
    "flat": _render_flat,
}


def render(arch_root: Path, *, by: str = "milestone", as_json: bool = False) -> str:
    if by not in VALID_BY:
        raise ValueError(f"invalid --by {by!r}; valid: {', '.join(VALID_BY)}")
    snap = _gather(arch_root)
    if as_json:
        referenced: set[str] = set()
        for m in snap.milestones:
            referenced.update(m["feature_ids"])
        unaffiliated = [f["id"] for f in snap.features if f["id"] not in referenced]
        return json.dumps(
            {
                "arch_root": str(arch_root),
                "by": by,
                "milestones": snap.milestones,
                "features": snap.features,
                "todos": snap.todos,
                "unaffiliated_feature_ids": unaffiliated,
            },
            indent=2,
        )
    body = _RENDERERS[by](snap)
    return f"arch_root: {arch_root}\nby: {by}\n\n{body}"
