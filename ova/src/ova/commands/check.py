"""ova check — validate arch/ structure and cross-references.

Validation buckets:
- required root files exist (overview / tech_stack / coding_standards / evolution / governance)
- index.yaml exists and matches the on-disk module set
- every module folder has the 4 required section md files
- every relative markdown link resolves to an existing file
- every ``#anchor`` in a link matches a heading slug in the target file

Findings carry a ``code`` and ``fix`` so the caller (typically Claude) can act
on each one without re-asking.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ova.fs_scan import scan_modules
from ova.migrations import load_index
from ova.paths import (
    INDEX_FILENAME,
    REQUIRED_ROOT_FILES,
    REQUIRED_SECTIONS,
)
from ova.topology import (
    extract_anchors,
    extract_links,
    is_external_url,
    split_anchor,
)


@dataclass(frozen=True)
class Finding:
    severity: str  # "error" | "warn"
    code: str
    location: str
    detail: str
    fix: str


def run(arch_root: Path) -> tuple[list[Finding], int]:
    """Run all checks against ``arch_root``; return ``(findings, exit_code)``.

    Exit code is 1 if any error-severity finding exists, else 0.
    """
    findings: list[Finding] = []

    findings.extend(_check_root_files(arch_root))
    fs_modules = scan_modules(arch_root)
    findings.extend(_check_required_sections(arch_root, fs_modules))
    findings.extend(_check_index_versus_fs(arch_root, fs_modules))
    findings.extend(_check_markdown_links(arch_root))
    findings.extend(_check_feature_references(arch_root))
    findings.extend(_check_milestone_features(arch_root))

    exit_code = 1 if any(f.severity == "error" for f in findings) else 0
    return findings, exit_code


def _check_milestone_features(arch_root: Path) -> list[Finding]:
    """Verify milestone ``features:`` ids exist + flag features in multiple non-done milestones.

    - ``dangling_feature_ref`` (error): a feature id listed in
      ``roadmap.yaml :: milestones[*].features`` is not registered in
      ``features.yaml``. Detach or restore.
    - ``feature_in_multiple_milestones`` (warn): a non-`done` feature is
      attached to two or more non-`done`/`cancelled` milestones. Usually a
      planning mistake; permit it (a feature genuinely shipping across
      milestones is legal) but surface for review.
    """
    from ova.migrations import load_features, load_roadmap

    findings: list[Finding] = []

    roadmap_doc = load_roadmap(arch_root)
    features_doc = load_features(arch_root)

    feature_status: dict[str, str] = {}
    for fe in features_doc.get("features") or []:
        from ova.commands import feature as feature_cmd

        view = feature_cmd._to_view(arch_root, fe)
        feature_status[view.id] = view.status

    feature_to_milestones: dict[str, list[str]] = {}
    for entry in roadmap_doc.get("milestones") or []:
        m_id = str(entry.get("id", ""))
        m_status = str(entry.get("status", ""))
        for fid_obj in entry.get("features") or []:
            fid = str(fid_obj)
            if fid not in feature_status:
                findings.append(
                    Finding(
                        severity="error",
                        code="dangling_feature_ref",
                        location=f"roadmap.yaml -> {m_id}.features",
                        detail=f"milestone {m_id} lists {fid!r} but no such feature in features.yaml",
                        fix=f"detach with `ova roadmap detach {m_id} {fid}` or restore the feature",
                    )
                )
                continue
            if m_status not in {"done", "cancelled"}:
                feature_to_milestones.setdefault(fid, []).append(m_id)

    for fid, m_ids in feature_to_milestones.items():
        if len(m_ids) >= 2 and feature_status.get(fid) != "verified":
            findings.append(
                Finding(
                    severity="warn",
                    code="feature_in_multiple_milestones",
                    location=f"features.yaml -> {fid}",
                    detail=(f"feature {fid} is attached to multiple active milestones: {', '.join(sorted(m_ids))}"),
                    fix=(
                        f"detach from one with `ova roadmap detach <m-id> {fid}` "
                        f"unless this feature genuinely ships across all of them"
                    ),
                )
            )

    return findings


def _check_feature_references(arch_root: Path) -> list[Finding]:
    """Verify feature ``modules:`` ids exist + todo ``feature:`` ids exist.

    Reads features.yaml + each feature md frontmatter for the modules: list;
    flags any module id not registered in index.yaml. Reads todo.yaml + each
    todo md frontmatter for the feature: field; flags any feature id not
    registered in features.yaml.
    """
    from ova import frontmatter
    from ova.migrations import load_features, load_index, load_todo

    findings: list[Finding] = []

    index = load_index(arch_root)
    registered_modules = set((index.get("modules") or {}).keys())

    features_doc = load_features(arch_root)
    feature_ids: set[str] = set()
    for entry in features_doc.get("features") or []:
        feature_id = str(entry.get("id", ""))
        feature_ids.add(feature_id)
        path = entry.get("path")
        if not isinstance(path, str):
            continue
        md_path = arch_root / path
        if not md_path.is_file():
            findings.append(
                Finding(
                    severity="error",
                    code="feature_md_missing",
                    location=f"features.yaml -> {feature_id}",
                    detail=f"index points at {path} but the file is absent",
                    fix=f"create {path} or remove the entry with `ova` (no command yet; manual edit)",
                )
            )
            continue
        fm, _ = frontmatter.read(md_path)
        for mod in fm.get("modules") or []:
            if str(mod) not in registered_modules:
                findings.append(
                    Finding(
                        severity="error",
                        code="feature_module_missing",
                        location=f"{path} -> modules: {mod}",
                        detail=f"feature claims module {mod!r} but it is not registered in index.yaml",
                        fix=f"register the module via `ova sync` after creating arch/{mod}/, or fix the modules: list",
                    )
                )

    todo_doc = load_todo(arch_root)
    for entry in todo_doc.get("todos") or []:
        path = entry.get("path")
        if not isinstance(path, str):
            continue
        md_path = arch_root / path
        if not md_path.is_file():
            continue
        fm, _ = frontmatter.read(md_path)
        feature_ref = fm.get("feature")
        if feature_ref and str(feature_ref) not in feature_ids:
            findings.append(
                Finding(
                    severity="error",
                    code="todo_feature_missing",
                    location=f"{path} -> feature: {feature_ref}",
                    detail=f"todo claims feature {feature_ref!r} but no such feature in features.yaml",
                    fix=f"create the feature via `ova feature add` or remove the feature: line from {path}",
                )
            )

    return findings


def _check_root_files(arch_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for stem in REQUIRED_ROOT_FILES:
        path = arch_root / f"{stem}.md"
        if not path.is_file():
            findings.append(
                Finding(
                    severity="error",
                    code="missing_root_file",
                    location=f"{stem}.md",
                    detail="required arch root file is missing",
                    fix=f"create arch/{stem}.md with the project's {stem.replace('_', ' ')} content",
                )
            )
    return findings


def _check_required_sections(arch_root: Path, fs_modules) -> list[Finding]:
    """Require module content to exist.

    A canonical v1.3 module is a single ``README.md`` — when present, no legacy
    section files are required. A legacy 4-tile module (no README) must still
    carry all of ``REQUIRED_SECTIONS`` or each missing one is an error, as
    before. (``ova check --rubric`` separately nudges legacy modules to migrate.)
    """
    findings: list[Finding] = []
    for module in fs_modules:
        if module.has_readme:
            continue
        for section in REQUIRED_SECTIONS:
            if section not in module.sections:
                findings.append(
                    Finding(
                        severity="error",
                        code="missing_required_section",
                        location=f"{module.id}/{section}.md",
                        detail=f"module {module.id} is missing required section '{section}'",
                        fix=(
                            f"add arch/{module.id}/README.md (preferred v1.3 shape), "
                            f"or create arch/{module.id}/{section}.md, or remove the folder"
                        ),
                    )
                )
    return findings


def _check_index_versus_fs(arch_root: Path, fs_modules) -> list[Finding]:
    findings: list[Finding] = []
    index_path = arch_root / INDEX_FILENAME
    if not index_path.is_file():
        findings.append(
            Finding(
                severity="error",
                code="missing_index",
                location=INDEX_FILENAME,
                detail="index.yaml does not exist",
                fix="run `ova sync` to bootstrap it",
            )
        )
        return findings

    index = load_index(arch_root)
    indexed_modules = index.get("modules") or {}
    indexed_ids = set(indexed_modules.keys())
    fs_ids = {m.id for m in fs_modules}

    for orphan in sorted(indexed_ids - fs_ids):
        findings.append(
            Finding(
                severity="warn",
                code="orphan_index_entry",
                location=f"index.yaml -> modules.{orphan}",
                detail="module entry has no corresponding folder under arch/",
                fix=f"restore arch/{orphan}/ or run `ova sync --prune`",
            )
        )
    for unregistered in sorted(fs_ids - indexed_ids):
        findings.append(
            Finding(
                severity="warn",
                code="unregistered_module",
                location=unregistered,
                detail="folder is a module on disk but not listed in index.yaml",
                fix="run `ova sync` to register it",
            )
        )
    return findings


def _check_markdown_links(arch_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    arch_root_resolved = arch_root.resolve()
    anchor_cache: dict[Path, set[str]] = {}

    def anchors_for(path: Path) -> set[str]:
        if path not in anchor_cache:
            anchor_cache[path] = extract_anchors(path)
        return anchor_cache[path]

    for md_path in sorted(arch_root.rglob("*.md")):
        rel_md = md_path.relative_to(arch_root).as_posix()
        for _, raw_target in extract_links(md_path):
            if is_external_url(raw_target):
                continue
            path_part, anchor = split_anchor(raw_target)

            if not path_part:
                if anchor and anchor not in anchors_for(md_path):
                    findings.append(
                        Finding(
                            severity="error",
                            code="broken_anchor",
                            location=f"{rel_md} -> #{anchor}",
                            detail="anchor not found in current file",
                            fix=f"add a heading whose slug is '{anchor}' or fix the anchor",
                        )
                    )
                continue

            try:
                resolved = (md_path.parent / path_part).resolve()
            except OSError:
                resolved = md_path.parent / path_part

            try:
                resolved.relative_to(arch_root_resolved)
            except ValueError:
                findings.append(
                    Finding(
                        severity="warn",
                        code="external_relative_link",
                        location=f"{rel_md} -> {raw_target}",
                        detail="relative link escapes arch/",
                        fix="restrict references to within arch/ or use an absolute URL",
                    )
                )
                continue

            if not resolved.exists():
                findings.append(
                    Finding(
                        severity="error",
                        code="broken_link",
                        location=f"{rel_md} -> {raw_target}",
                        detail="target file does not exist",
                        fix=f"create {resolved.relative_to(arch_root_resolved).as_posix()} or fix the link",
                    )
                )
                continue

            if anchor:
                if not resolved.is_file():
                    continue
                if anchor not in anchors_for(resolved):
                    rel_target = resolved.relative_to(arch_root_resolved).as_posix()
                    findings.append(
                        Finding(
                            severity="error",
                            code="broken_anchor",
                            location=f"{rel_md} -> {raw_target}",
                            detail=f"target file has no heading whose slug is '{anchor}'",
                            fix=f"add a matching heading to {rel_target} or fix the anchor",
                        )
                    )
    return findings


def render(findings: list[Finding], arch_root: Path) -> str:
    n_errors = sum(1 for f in findings if f.severity == "error")
    n_warns = sum(1 for f in findings if f.severity == "warn")
    lines: list[str] = [
        f"arch_root: {arch_root}",
        f"findings: {len(findings)}",
    ]
    for f in findings:
        lines.append("")
        lines.append(f"[{f.severity}] {f.code}: {f.location}")
        lines.append(f"  detail: {f.detail}")
        lines.append(f"  fix: {f.fix}")
    lines.append("")
    lines.append(f"summary: {n_errors} errors, {n_warns} warnings")
    return "\n".join(lines)
