"""ova audit — surface drift signals that need agent or human attention.

Phase 1 covers foundation drift only: every module records the foundation hashes
it last reconciled against (``foundation_seen``); when those drift from the
current ``foundation_hashes`` in index.yaml, the module is flagged. Confidence
is ``high`` if the module's md files explicitly reference the changed foundation
file via a relative link, ``low`` if the module merely inherits implicitly.

The agent is expected to read the diff and the affected module's md files to
decide semantic impact; CLI does not attempt that judgement.

Future phases will add: stale-code detection (mtime > module.updated),
non-hierarchical cross-references, etc.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ova.fs_scan import scan_modules
from ova.migrations import load_index
from ova.paths import FOUNDATION_FILES, INDEX_FILENAME
from ova.topology import extract_links, is_external_url, split_anchor


@dataclass(frozen=True)
class DriftSignal:
    confidence: str  # "high" | "low"
    module_id: str
    foundation: str
    seen: str
    current: str
    reason: str


def _module_explicitly_references(
    module_path: Path,
    arch_root: Path,
    foundation_stem: str,
) -> bool:
    """Return True if any md file in ``module_path`` links to ``arch/<foundation_stem>.md``."""
    expected = (arch_root / f"{foundation_stem}.md").resolve()
    for md_path in module_path.glob("*.md"):
        for _, raw_target in extract_links(md_path):
            if is_external_url(raw_target):
                continue
            path_part, _ = split_anchor(raw_target)
            if not path_part:
                continue
            try:
                resolved = (md_path.parent / path_part).resolve()
            except OSError:
                continue
            if resolved == expected:
                return True
    return False


def run(arch_root: Path) -> tuple[list[DriftSignal], dict[str, str], int]:
    """Return ``(signals, current_foundation_hashes, exit_code)``.

    Exit code is 0 when no drift detected, 1 otherwise. Drift is informational —
    the agent decides per-module whether to update mds or just ack.
    """
    index_path = arch_root / INDEX_FILENAME
    if not index_path.is_file():
        return [], {}, 1

    index = load_index(arch_root)
    current = {k: str(v) for k, v in (index.get("foundation_hashes") or {}).items()}
    modules = index.get("modules") or {}
    fs_modules = {m.id: m for m in scan_modules(arch_root)}

    signals: list[DriftSignal] = []
    for mod_id in sorted(modules.keys()):
        entry = modules[mod_id] or {}
        seen = {k: str(v) for k, v in (entry.get("foundation_seen") or {}).items()}
        for stem in FOUNDATION_FILES:
            current_hash = current.get(stem, "")
            seen_hash = seen.get(stem, "")
            if current_hash and current_hash == seen_hash:
                continue
            if not current_hash and not seen_hash:
                continue
            scan = fs_modules.get(mod_id)
            explicit = bool(scan and _module_explicitly_references(scan.path, arch_root, stem))
            confidence = "high" if explicit else "low"
            reason = (
                "module md explicitly references the foundation file"
                if explicit
                else "module inherits the foundation file implicitly"
            )
            signals.append(
                DriftSignal(
                    confidence=confidence,
                    module_id=mod_id,
                    foundation=stem,
                    seen=seen_hash or "(none)",
                    current=current_hash or "(removed)",
                    reason=reason,
                )
            )

    exit_code = 1 if signals else 0
    return signals, current, exit_code


def render(signals: list[DriftSignal], current_hashes: dict[str, str], arch_root: Path) -> str:
    lines: list[str] = [f"arch_root: {arch_root}"]
    if current_hashes:
        lines.append("foundation_hashes:")
        for stem in FOUNDATION_FILES:
            if stem in current_hashes:
                lines.append(f"  {stem}: {current_hashes[stem]}")

    lines.append(f"drift: {len(signals)}")
    high = [s for s in signals if s.confidence == "high"]
    low = [s for s in signals if s.confidence == "low"]
    for s in signals:
        lines.append("")
        lines.append(f"[{s.confidence}] {s.module_id}")
        lines.append(f"  foundation: {s.foundation}")
        lines.append(f"  seen: {s.seen}")
        lines.append(f"  current: {s.current}")
        lines.append(f"  reason: {s.reason}")
        lines.append(
            "  fix: review the foundation diff; update module mds if affected, "
            "then bump foundation_seen (via `ova ack` / `ova set`, Phase 2)"
        )
    lines.append("")
    lines.append(f"summary: {len(high)} high-confidence, {len(low)} low-confidence")
    return "\n".join(lines)
