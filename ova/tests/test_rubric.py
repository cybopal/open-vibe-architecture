"""Tests for the question-set-v1.3 §6.2 rubric grader (ova.rubric)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from ova import rubric

# arch_md_last_verified is stamped fresh at import so the >90d freshness check
# (rule 16) never turns the conformant fixture stale as wall-clock time passes.
DECL_V13 = (
    """\
## 3.0 Module declaration block

```yaml
---
trust_class: internal-trusted
module_layer: services
module_type:
  - public-api
overlays_applied:
  - O-service
  - L-public-api
responsibility_delegation:
  wire-schema-x: other/module
slo_maturity: L0
hardrt_maturity: N/A
audit_posture: none
external_clients: 0
arch_md_last_verified: __DATE__
---
```
"""
).replace("__DATE__", date.today().isoformat())


def _matrix(rows: list[tuple[str, str, str, str]], schema: str = "1.3", subsectioned: bool = True) -> str:
    """Render an answer matrix. rows = (qid, answer, anchor, rationale)."""
    out = [f"## Answer matrix\n\n> Schema: question-set-v{schema}\n"]
    if subsectioned:
        out.append("### Baseline\n")
    out.append("| Q | 答 | anchor | rationale |")
    out.append("|---|---|---|---|")
    for qid, ans, anc, rat in rows:
        out.append(f"| {qid} | {ans} | {anc} | {rat} |")
    return "\n".join(out) + "\n"


def _conformant_rows() -> list[tuple[str, str, str, str]]:
    """Every baseline question + the O-service & L-public-api overlay questions.

    Plain ✅ pointing at §0, EXCEPT the rows the §3.0 block folds away — those
    are written fold-consistent (N/A or ✅ folded) so the conformant doc passes
    the fold-consistency rules (12/14/15) clean, not just the structural ones.
    """
    # qid -> (answer, anchor, rationale) override for fold-folded questions
    folded = {
        "Q8.3": ("N/A", "—", "slo_maturity=L0"),
        "Q8.4": ("N/A", "—", "slo_maturity=L0"),
        "Q8.5": ("N/A", "—", "slo_maturity=L0"),
        "Q10.3": ("✅ (folded)", "—", "audit_posture=none"),
        "LA.1": ("✅ (folded)", "—", "external_clients=0 lockstep-internal"),
        "LA.2": ("✅ (folded)", "—", "external_clients=0 lockstep-internal"),
        "LA.3": ("✅ (folded)", "—", "external_clients=0 lockstep-internal"),
        "LA.4": ("✅ (folded)", "—", "external_clients=0 lockstep-internal"),
    }
    rows: list[tuple[str, str, str, str]] = []
    for qids in rubric.BASELINE.values():
        for q in qids:
            qid = f"Q{q}"
            rows.append((qid, *folded.get(qid, ("✅", "§0", "—"))))
    for ov in ("O-service", "L-public-api"):
        for q in rubric.OVERLAY_QUESTIONS[ov]:
            rows.append((q, *folded.get(q, ("✅", "§0", "—"))))
    return rows


def _write_module(arch: Path, name: str, body: str) -> Path:
    folder = arch / name
    folder.mkdir(parents=True, exist_ok=True)
    readme = folder / "README.md"
    readme.write_text(body, encoding="utf-8")
    return readme


def _conformant_doc() -> str:
    return f"# mod\n\n{DECL_V13}\n## 0 Identity\n\nbody.\n\n{_matrix(_conformant_rows())}"


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------


def test_extract_declaration_parses_block():
    decl, err = rubric.extract_declaration(DECL_V13)
    assert err is None
    assert decl["module_layer"] == "services"
    assert decl["external_clients"] == 0
    assert decl["module_type"] == ["public-api"]


def test_extract_declaration_absent():
    decl, err = rubric.extract_declaration("# just a title\n\nno block here\n")
    assert decl is None and err is None


def test_extract_matrix_schema_and_rows():
    m = rubric.extract_matrix(_matrix([("Q1.1", "✅", "§0", "—"), ("Q1.2", "N/A", "—", "n/a here")]))
    assert m is not None
    assert m.schema_version == "1.3"
    assert ("1.1", "✅", "§0", "—") in m.rows
    assert m.n_rows == 2


def test_normalize_qid_variants():
    assert rubric._normalize_qid("Q10.1b") == "10.1"
    assert rubric._normalize_qid("Q5.4") == "5.4"
    assert rubric._normalize_qid("OS.3") == "OS.3"
    assert rubric._normalize_qid("LE.10") == "LE.10"
    assert rubric._normalize_qid("---") is None


# --------------------------------------------------------------------------
# grading: the conformant doc passes clean
# --------------------------------------------------------------------------


def test_conformant_v13_doc_is_clean(tmp_path: Path):
    arch = tmp_path / "arch"
    rd = _write_module(arch, "mod", _conformant_doc())
    findings = rubric.grade_module(rd, arch)
    assert findings == [], [f"{f.severity}:{f.code} {f.detail}" for f in findings]


# --------------------------------------------------------------------------
# grading: each rule fires on a crafted defect
# --------------------------------------------------------------------------


def _codes(findings) -> set[str]:
    return {f.code for f in findings}


def test_missing_declaration_and_matrix(tmp_path: Path):
    arch = tmp_path / "arch"
    rd = _write_module(arch, "mod", "# legacy doc\n\nprose only, no §3.0, no matrix\n")
    codes = _codes(rubric.grade_module(rd, arch))
    assert "missing_declaration_block" in codes
    assert "missing_answer_matrix" in codes


def test_enum_violation_is_error(tmp_path: Path):
    arch = tmp_path / "arch"
    bad_decl = DECL_V13.replace("audit_posture: none", "audit_posture: trace-only")
    rd = _write_module(arch, "mod", f"# m\n{bad_decl}\n## 0 x\n{_matrix(_conformant_rows())}")
    findings = rubric.grade_module(rd, arch)
    enum = [f for f in findings if f.code == "declaration_enum_invalid"]
    assert enum and enum[0].severity == "error"


def test_external_clients_not_int_warns(tmp_path: Path):
    arch = tmp_path / "arch"
    bad = DECL_V13.replace("external_clients: 0", "external_clients: yes")
    rd = _write_module(arch, "mod", f"# m\n{bad}\n## 0 x\n{_matrix(_conformant_rows())}")
    assert "declaration_external_clients_not_int" in _codes(rubric.grade_module(rd, arch))


def test_bare_todo_and_nonstandard_token(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = _conformant_rows()
    rows[0] = ("Q1.1", "⚠️ TODO", "—", "")  # bare todo
    rows[1] = ("Q1.2", "⚠️ awkward", "—", "")  # nonstandard
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    codes = _codes(rubric.grade_module(rd, arch))
    assert "todo_bare" in codes
    assert "answer_token_nonstandard" in codes


def test_todo_subtype_needs_rationale_keyword(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = _conformant_rows()
    rows[0] = ("Q1.1", "⚠️ TODO-blocked", "—", "no keyword here")  # missing ETA/blocked kw
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    assert "todo_rationale_incomplete" in _codes(rubric.grade_module(rd, arch))


def test_folded_checkmark_exempt_from_anchor(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = _conformant_rows()
    rows[0] = ("Q1.1", "✅ (folded)", "—", "trust_class=internal-trusted")  # folded, no anchor — OK
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    assert "checkmark_anchor_unresolved" not in _codes(rubric.grade_module(rd, arch))


def test_broken_section_anchor_flagged(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = _conformant_rows()
    rows[0] = ("Q1.1", "✅", "§9.9", "—")  # §9.9 has no heading
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    assert "checkmark_anchor_unresolved" in _codes(rubric.grade_module(rd, arch))


def test_inline_prose_evidence_not_flagged_as_broken_anchor(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = _conformant_rows()
    rows[0] = ("Q1.1", "✅ deterministic given fixed inputs", "no §ref just prose", "—")
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    assert "checkmark_anchor_unresolved" not in _codes(rubric.grade_module(rd, arch))


def test_baseline_coverage_gap_is_error(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = [r for r in _conformant_rows() if r[0] != "Q7.3"]  # drop one baseline row
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    findings = rubric.grade_module(rd, arch)
    miss = [f for f in findings if f.code == "baseline_question_missing"]
    assert miss and any("7.3" in f.detail for f in miss)
    assert miss[0].severity == "error"


def test_overlay_coverage_gap_is_error(tmp_path: Path):
    arch = tmp_path / "arch"
    rows = [r for r in _conformant_rows() if r[0] != "OS.3"]  # drop an O-service overlay row
    rd = _write_module(arch, "mod", f"# m\n{DECL_V13}\n## 0 x\n{_matrix(rows)}")
    codes = _codes(rubric.grade_module(rd, arch))
    assert "overlay_question_missing" in codes


def test_outdated_schema_warns_and_skips_coverage(tmp_path: Path):
    arch = tmp_path / "arch"
    # v1 schema, and a near-empty matrix: coverage must NOT fire (ids don't align)
    body = f"# m\n{DECL_V13}\n## 0 x\n{_matrix([('Q1.1', '✅', '§0', '—')], schema='1')}"
    rd = _write_module(arch, "mod", body)
    codes = _codes(rubric.grade_module(rd, arch))
    assert "schema_version_outdated" in codes
    assert "baseline_question_missing" not in codes


def test_legacy_4tile_module_warns(tmp_path: Path):
    arch = tmp_path / "arch"
    mod = arch / "old"
    mod.mkdir(parents=True)
    for s in ("intent", "structure", "semantics", "physical"):
        (mod / f"{s}.md").write_text(f"# {s}\n", encoding="utf-8")
    findings = rubric.grade_tree(arch)
    codes = {f.code for f in findings}
    assert "legacy_4tile_module" in codes


def test_grade_tree_grades_readme_and_flags_legacy(tmp_path: Path):
    arch = tmp_path / "arch"
    _write_module(arch, "newmod", _conformant_doc())  # v1.3 README — graded
    legacy = arch / "oldmod"
    legacy.mkdir(parents=True)
    (legacy / "intent.md").write_text("# intent\n", encoding="utf-8")  # 4-tile — flagged
    codes = {f.code for f in rubric.grade_tree(arch)}
    assert "legacy_4tile_module" in codes
    # the conformant README module contributes no errors
    errs = [f for f in rubric.grade_tree(arch) if f.severity == "error" and "newmod" in f.location]
    assert errs == []


def test_grade_tree_skips_arch_root_readme(tmp_path: Path):
    arch = tmp_path / "arch"
    arch.mkdir()
    (arch / "README.md").write_text("# root\n", encoding="utf-8")  # arch-root README, not a module
    _write_module(arch, "mod", _conformant_doc())
    mods = rubric.find_readme_modules(arch)
    assert [m.parent.name for m in mods] == ["mod"]


# --------------------------------------------------------------------------
# fold consistency (§6.2 rules 11b / 12 / 14 / 15) + freshness (16)
# --------------------------------------------------------------------------


def _doc(decl: str = DECL_V13, rows: list | None = None) -> str:
    rows = _conformant_rows() if rows is None else rows
    return f"# mod\n\n{decl}\n## 0 Identity\n\nbody.\n\n{_matrix(rows)}"


def _set_row(rows: list, qid: str, answer: str, anchor: str = "—", rationale: str = "—") -> list:
    return [(qid, answer, anchor, rationale) if r[0] == qid else r for r in rows]


def _grade(tmp_path: Path, body: str, **kw) -> set[str]:
    return _codes(rubric.grade_module(_write_module(tmp_path / "arch", "mod", body), tmp_path / "arch", **kw))


def test_fold_inconsistent_slo(tmp_path: Path):
    # slo_maturity=L0 but Q8.4 answers a substantive ✅ (claims an SLO target)
    rows = _set_row(_conformant_rows(), "Q8.4", "✅", "§0", "—")
    assert "fold_inconsistent_slo" in _grade(tmp_path, _doc(rows=rows))


def test_fold_inconsistent_audit(tmp_path: Path):
    rows = _set_row(_conformant_rows(), "Q10.3", "✅", "§0", "—")  # audit_posture=none but ✅
    assert "fold_inconsistent_audit" in _grade(tmp_path, _doc(rows=rows))


def test_fold_inconsistent_public_api(tmp_path: Path):
    rows = _set_row(_conformant_rows(), "LA.1", "✅", "§0", "—")  # ext_clients=0 but LA.1 unfolded
    assert "fold_inconsistent_public_api" in _grade(tmp_path, _doc(rows=rows))


def test_fold_missing_soft_note(tmp_path: Path):
    decl = DECL_V13.replace("slo_maturity: L0", "slo_maturity: L0-with-soft-notes")
    rows = _set_row(_conformant_rows(), "Q8.6", "N/A", "—", "no soft note")  # needs a qualitative obs
    assert "fold_missing_soft_note" in _grade(tmp_path, _doc(decl=decl, rows=rows))


def test_fold_rationale_stale_cross_tier(tmp_path: Path):
    # §3.0 says slo_maturity=L0, but an N/A rationale cites a different TIER (L1)
    rows = _set_row(_conformant_rows(), "Q8.3", "N/A", "—", "slo_maturity=L1")
    assert "fold_rationale_stale" in _grade(tmp_path, _doc(rows=rows))


def test_fold_rationale_same_tier_not_flagged(tmp_path: Path):
    # "L0" abbreviating "L0-with-soft-notes" is the same tier — must NOT flag
    decl = DECL_V13.replace("slo_maturity: L0", "slo_maturity: L0-with-soft-notes")
    rows = _set_row(_conformant_rows(), "Q8.6", "✅ sub-ms on target device", "§0", "—")  # satisfy soft-note
    assert "fold_rationale_stale" not in _grade(tmp_path, _doc(decl=decl, rows=rows))


def test_arch_md_stale_warns_past_90_days(tmp_path: Path):
    old = (date.today() - timedelta(days=200)).isoformat()
    decl = DECL_V13.replace(f"arch_md_last_verified: {date.today().isoformat()}", f"arch_md_last_verified: {old}")
    assert "arch_md_stale" in _grade(tmp_path, _doc(decl=decl))


def test_arch_md_recent_not_stale(tmp_path: Path):
    # the conformant fixture is stamped today → never stale
    assert "arch_md_stale" not in _grade(tmp_path, _conformant_doc())


# --------------------------------------------------------------------------
# Mutation suite — the anti-rubber-stamp guard. Each mutation injects exactly
# one defect; the grader MUST catch it, AND the unmutated conformant doc must
# NOT raise that code (so the rule fires on the defect, not the fixture).
# --------------------------------------------------------------------------

_OLD_DATE = (date.today() - timedelta(days=200)).isoformat()
_TODAY = date.today().isoformat()

MUTATIONS = [
    (
        "enum",
        lambda: _doc(decl=DECL_V13.replace("audit_posture: none", "audit_posture: trace-only")),
        "declaration_enum_invalid",
    ),
    (
        "ext_clients_type",
        lambda: _doc(decl=DECL_V13.replace("external_clients: 0", "external_clients: yes")),
        "declaration_external_clients_not_int",
    ),
    ("bare_todo", lambda: _doc(rows=_set_row(_conformant_rows(), "Q1.1", "⚠️ TODO")), "todo_bare"),
    (
        "nonstandard_token",
        lambda: _doc(rows=_set_row(_conformant_rows(), "Q1.1", "⚠️ awkward")),
        "answer_token_nonstandard",
    ),
    ("baseline_gap", lambda: _doc(rows=[r for r in _conformant_rows() if r[0] != "Q7.3"]), "baseline_question_missing"),
    ("overlay_gap", lambda: _doc(rows=[r for r in _conformant_rows() if r[0] != "OS.3"]), "overlay_question_missing"),
    (
        "broken_anchor",
        lambda: _doc(rows=_set_row(_conformant_rows(), "Q1.1", "✅", "§9.9", "—")),
        "checkmark_anchor_unresolved",
    ),
    ("fold_slo", lambda: _doc(rows=_set_row(_conformant_rows(), "Q8.4", "✅", "§0", "—")), "fold_inconsistent_slo"),
    (
        "fold_audit",
        lambda: _doc(rows=_set_row(_conformant_rows(), "Q10.3", "✅", "§0", "—")),
        "fold_inconsistent_audit",
    ),
    (
        "fold_public_api",
        lambda: _doc(rows=_set_row(_conformant_rows(), "LA.2", "✅", "§0", "—")),
        "fold_inconsistent_public_api",
    ),
    (
        "fold_stale",
        lambda: _doc(rows=_set_row(_conformant_rows(), "Q8.3", "N/A", "—", "slo_maturity=L2")),
        "fold_rationale_stale",
    ),
    (
        "stale_date",
        lambda: _doc(decl=DECL_V13.replace(f"arch_md_last_verified: {_TODAY}", f"arch_md_last_verified: {_OLD_DATE}")),
        "arch_md_stale",
    ),
]


@pytest.mark.parametrize("name,build,expected", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_mutation_is_caught(tmp_path: Path, name: str, build, expected: str):
    clean = _grade(tmp_path, _conformant_doc())
    assert expected not in clean, f"fixture not clean for {name!r}: {expected} present before mutation"
    mutated = _grade(tmp_path, build())
    assert expected in mutated, f"mutation {name!r} not caught (rule {expected} is a dead/rubber-stamp rule)"
