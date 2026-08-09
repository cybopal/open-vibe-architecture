"""ova roadmap — manage milestones in arch/roadmap.yaml.

Roadmap captures larger-than-todo planning units: milestones with target dates,
a coarse status, and an explicit list of feature ids the milestone covers.

Same agent-first invariants as the rest of ova: CLI never writes prose; only
persists structured state. The milestone↔feature linkage is **single-direction**:
the milestone holds a `features: [...]` list pointing at feature ids; feature md
frontmatter has no reverse `milestone:` field. This keeps writes one-sided —
agents attach / detach via this command, not by editing feature md.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from ova.migrations import load_features, load_roadmap
from ova.paths import ROADMAP_FILENAME
from ova.yaml_io import dump_yaml

VALID_STATUSES = ("planned", "in_progress", "done", "cancelled")
FROZEN_STATUSES = ("done", "cancelled")
SCHEMA_VERSION = 2


def _migrate_v1_to_v2(doc: CommentedMap, _arch_root: Path) -> CommentedMap:
    """Schema 1 → 2: each milestone gains an empty ``features: []`` list.

    Pure additive; preserves existing fields, comments, and key order. Per the
    framework, this function MUST NOT bump schema_version or save — the
    migrate_doc dispatcher handles both.
    """
    for entry in doc.get("milestones") or []:
        if "features" not in entry:
            entry["features"] = CommentedSeq()
    return doc


# Map of "from-version" → migrator. See migrations.migrate_doc for dispatch.
MIGRATORS: dict[int, Callable[[CommentedMap, Path], CommentedMap]] = {1: _migrate_v1_to_v2}


def _empty_doc() -> CommentedMap:
    doc = CommentedMap()
    doc["schema_version"] = SCHEMA_VERSION
    doc["next_id"] = 1
    doc["milestones"] = CommentedSeq()
    doc.yaml_set_start_comment("ova roadmap\nAuto-managed by ova; do not hand-edit.\n")
    return doc


def _load_doc(arch_root: Path) -> CommentedMap:
    return load_roadmap(arch_root)


def _save_doc(doc: CommentedMap, arch_root: Path) -> None:
    dump_yaml(doc, arch_root / ROADMAP_FILENAME)


def _next_id(doc: CommentedMap) -> str:
    n = int(doc.get("next_id", 1))
    doc["next_id"] = n + 1
    return f"m-{n:03d}"


def _find(doc: CommentedMap, milestone_id: str) -> CommentedMap:
    for entry in doc.get("milestones") or []:
        if entry.get("id") == milestone_id:
            return entry
    raise KeyError(f"milestone {milestone_id!r} not found in roadmap.yaml")


def _resolve_date_or_blank(value: str | None) -> str:
    if value is None or value == "":
        return ""
    if value == "today":
        return date.today().isoformat()
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"date must be ISO (YYYY-MM-DD) or 'today'; got {value!r}") from exc
    return value


def _known_feature_ids(arch_root: Path) -> set[str]:
    doc = load_features(arch_root)
    return {str(e.get("id", "")) for e in (doc.get("features") or []) if e.get("id")}


def _ensure_features_exist(arch_root: Path, feature_ids: list[str]) -> None:
    """Raise ``KeyError`` listing any feature ids not registered in features.yaml."""
    if not feature_ids:
        return
    known = _known_feature_ids(arch_root)
    unknown = [fid for fid in feature_ids if fid not in known]
    if unknown:
        raise KeyError(f"unknown_feature: {', '.join(unknown)}")


def _refuse_if_frozen(entry: CommentedMap, op: str) -> None:
    status = str(entry.get("status", ""))
    if status in FROZEN_STATUSES:
        raise ValueError(f"milestone_frozen: cannot {op} on milestone with status={status}")


@dataclass(frozen=True)
class MilestoneView:
    id: str
    title: str
    status: str
    target_date: str
    completed_date: str
    notes: str
    features: list[str]


def _to_view(entry: CommentedMap) -> MilestoneView:
    return MilestoneView(
        id=str(entry.get("id", "")),
        title=str(entry.get("title", "")),
        status=str(entry.get("status", "")),
        target_date=str(entry.get("target_date", "")),
        completed_date=str(entry.get("completed_date", "")),
        notes=str(entry.get("notes", "")),
        features=[str(x) for x in (entry.get("features") or [])],
    )


# ---- commands -------------------------------------------------------------- #


def add(
    arch_root: Path,
    *,
    title: str,
    target_date: str | None,
    notes: str | None,
    features: list[str] | None = None,
) -> str:
    if not title.strip():
        raise ValueError("title must not be empty")
    resolved_target = _resolve_date_or_blank(target_date)
    feature_ids = list(features or [])
    _ensure_features_exist(arch_root, feature_ids)

    doc = _load_doc(arch_root)
    milestone_id = _next_id(doc)
    entry = CommentedMap()
    entry["id"] = milestone_id
    entry["title"] = title
    entry["status"] = "planned"
    entry["target_date"] = resolved_target
    entry["completed_date"] = ""
    entry["notes"] = notes or ""
    feats = CommentedSeq()
    for fid in feature_ids:
        feats.append(fid)
    entry["features"] = feats
    doc["milestones"].append(entry)
    _save_doc(doc, arch_root)
    lines = [
        f"milestone_added: {milestone_id}",
        f"  title: {title}",
        f"  target_date: {resolved_target or '(none)'}",
    ]
    if feature_ids:
        lines.append(f"  features: {', '.join(feature_ids)}")
    return "\n".join(lines)


def start(arch_root: Path, *, milestone_id: str) -> str:
    doc = _load_doc(arch_root)
    entry = _find(doc, milestone_id)
    if entry.get("status") == "in_progress":
        return f"no_change: {milestone_id} already in_progress"
    entry["status"] = "in_progress"
    _save_doc(doc, arch_root)
    return f"milestone_started: {milestone_id}"


def complete(arch_root: Path, *, milestone_id: str) -> str:
    doc = _load_doc(arch_root)
    entry = _find(doc, milestone_id)
    if entry.get("status") == "done":
        return f"no_change: {milestone_id} already done"
    entry["status"] = "done"
    entry["completed_date"] = date.today().isoformat()
    _save_doc(doc, arch_root)
    return f"milestone_completed: {milestone_id}\n  completed_date: {entry['completed_date']}"


def cancel(arch_root: Path, *, milestone_id: str) -> str:
    doc = _load_doc(arch_root)
    entry = _find(doc, milestone_id)
    if entry.get("status") == "cancelled":
        return f"no_change: {milestone_id} already cancelled"
    entry["status"] = "cancelled"
    entry["completed_date"] = date.today().isoformat()
    _save_doc(doc, arch_root)
    return f"milestone_cancelled: {milestone_id}"


def attach(arch_root: Path, *, milestone_id: str, feature_ids: list[str]) -> str:
    """Attach one or more feature ids to a milestone.

    Idempotent: re-attaching an already-attached feature is a no-op (not an
    error). Refuses on `done` / `cancelled` milestones with `milestone_frozen`.
    Raises `KeyError` (`unknown_feature: ...`) if any feature id isn't in
    features.yaml.
    """
    if not feature_ids:
        raise ValueError("specify at least one feature id to attach")
    _ensure_features_exist(arch_root, feature_ids)

    doc = _load_doc(arch_root)
    entry = _find(doc, milestone_id)
    _refuse_if_frozen(entry, "attach")

    current = entry.get("features")
    if current is None:
        current = CommentedSeq()
        entry["features"] = current
    existing = {str(f) for f in current}
    added: list[str] = []
    for fid in feature_ids:
        if fid in existing:
            continue
        current.append(fid)
        existing.add(fid)
        added.append(fid)

    if not added:
        return f"no_change: all of {', '.join(feature_ids)} already attached to {milestone_id}"

    _save_doc(doc, arch_root)
    return "\n".join(
        [
            f"features_attached: {milestone_id}",
            *[f"  + {fid}" for fid in added],
        ]
    )


def detach(arch_root: Path, *, milestone_id: str, feature_ids: list[str]) -> str:
    """Detach feature ids from a milestone.

    Loud: errors with `not_attached` if any of the requested ids isn't
    currently attached. Refuses on `done` / `cancelled` milestones.
    """
    if not feature_ids:
        raise ValueError("specify at least one feature id to detach")

    doc = _load_doc(arch_root)
    entry = _find(doc, milestone_id)
    _refuse_if_frozen(entry, "detach")

    current = entry.get("features") or CommentedSeq()
    current_set = {str(f) for f in current}
    missing = [fid for fid in feature_ids if fid not in current_set]
    if missing:
        raise KeyError(f"not_attached: {', '.join(missing)} (milestone {milestone_id})")

    # Rebuild the seq preserving order, dropping detached ids.
    keep = CommentedSeq()
    for fid_obj in current:
        fid = str(fid_obj)
        if fid not in feature_ids:
            keep.append(fid_obj)
    entry["features"] = keep
    _save_doc(doc, arch_root)
    return "\n".join(
        [
            f"features_detached: {milestone_id}",
            *[f"  - {fid}" for fid in feature_ids],
        ]
    )


def show(arch_root: Path, *, milestone_id: str, as_json: bool = False) -> str:
    doc = _load_doc(arch_root)
    entry = _find(doc, milestone_id)
    view = _to_view(entry)

    # Pull current per-feature status from features.yaml + each feature's md.
    from ova.commands import feature as feature_cmd

    feat_doc = load_features(arch_root)
    feat_views: dict[str, feature_cmd.FeatureView] = {}
    for fe in feat_doc.get("features") or []:
        fv = feature_cmd._to_view(arch_root, fe)
        feat_views[fv.id] = fv

    if as_json:
        return json.dumps(
            {
                "id": view.id,
                "title": view.title,
                "status": view.status,
                "target_date": view.target_date,
                "completed_date": view.completed_date,
                "notes": view.notes,
                "features": [
                    {
                        "id": fid,
                        "title": feat_views[fid].title if fid in feat_views else "(unknown)",
                        "status": feat_views[fid].status if fid in feat_views else "(unknown)",
                        "ticked": feat_views[fid].ticked if fid in feat_views else 0,
                        "total": feat_views[fid].total if fid in feat_views else 0,
                    }
                    for fid in view.features
                ],
            },
            indent=2,
        )

    lines = [
        f"milestone: {view.id}",
        f"title: {view.title}",
        f"status: {view.status}",
        f"target_date: {view.target_date or '(none)'}",
        f"completed_date: {view.completed_date or '(none)'}",
        f"notes: {view.notes or '(none)'}",
        f"features: {len(view.features)}",
    ]
    if view.features:
        lines.append("")
        for fid in view.features:
            fv = feat_views.get(fid)
            if fv is None:
                lines.append(f"  ! {fid}  (DANGLING — not in features.yaml)")
            else:
                progress = f"{fv.ticked}/{fv.total}" if fv.total else "—"
                lines.append(f"  - {fid}  {fv.status.ljust(11)} {progress.rjust(5)}  {fv.title}")
    return "\n".join(lines)


def list_milestones(
    arch_root: Path,
    *,
    show_all: bool,
    as_json: bool,
) -> str:
    doc = _load_doc(arch_root)
    items = [_to_view(e) for e in (doc.get("milestones") or [])]
    if not show_all:
        items = [m for m in items if m.status not in {"done", "cancelled"}]

    if as_json:
        return json.dumps(
            {"arch_root": str(arch_root), "milestones": [asdict(m) for m in items]},
            indent=2,
        )

    header = f"milestones: {len(items)}"
    if not show_all:
        header += " (filter: status in planned|in_progress)"
    lines: list[str] = [f"arch_root: {arch_root}", header]
    if not items:
        return "\n".join(lines)
    id_w = max(len(m.id) for m in items)
    status_w = max(len(m.status) for m in items)
    feat_label = lambda m: f"{len(m.features)} features"  # noqa: E731
    feat_w = max(len(feat_label(m)) for m in items)
    target_w = max(len(m.target_date or "(none)") for m in items)
    lines.append("")
    for m in items:
        target = m.target_date or "(none)"
        line = (
            f"{m.id.ljust(id_w)}  {m.status.ljust(status_w)}  "
            f"{feat_label(m).rjust(feat_w)}  {target.ljust(target_w)}  {m.title}"
        )
        lines.append(line)
        if m.completed_date:
            lines.append(f"  {' ' * (id_w + 2)}completed: {m.completed_date}")
    return "\n".join(lines)
