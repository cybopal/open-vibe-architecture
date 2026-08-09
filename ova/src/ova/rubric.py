"""ova rubric grader — the question-set-v1.3 §6.2 lint.

`ova check` (structural) validates the *plumbing* of an arch/ tree: that the
right files exist and that links/anchors/index entries resolve. It does NOT
look at whether a module README actually *answers the rubric*. That gap is
the whole intellectual core of open-vibe-architecture: the question-set
(``arch/question-set-v1.3.md``) defines ~54 baseline questions + overlays
that every module README is supposed to answer via a §3.0 declaration block
+ a terminal ``## Answer matrix``. Until this module existed, that contract
was enforced only by agent discipline.

This module implements the machine side of that contract:

- parse the §3.0 *module declaration block* (a fenced ``yaml`` codeblock with
  trust_class / module_layer / module_type / slo_maturity / ... );
- parse the terminal ``## Answer matrix`` (its ``> Schema:`` header + the
  markdown table rows, single or G-subsectioned, 3-col legacy or 4-col v1.1+);
- run the §6.2 rule set over the pair and emit ``Finding`` objects in the same
  shape ``ova check`` already uses, so the two surfaces render together.

It is intentionally **schema-version-aware**: a README that declares
``> Schema: question-set-v1`` predates most of the v1.3 question ids, so we do
not flood it with "missing Q10.1b" noise — we emit one "upgrade your schema
header" finding and run only the version-agnostic checks (declaration enums,
answer-token validity, anchor resolution). Full baseline coverage is enforced
only on docs that declare v1.3.

Discovery differs from ``ova check`` too: a v1.3 module is a folder with a
``README.md`` (not the legacy 4-tile section files), so ``fs_scan.scan_modules``
cannot see it. ``grade_tree`` finds modules by walking for ``README.md``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ova.commands.check import Finding
from ova.topology import slugify
from ova.yaml_io import make_yaml

# --------------------------------------------------------------------------
# Rubric catalog (question-set-v1.3)
# --------------------------------------------------------------------------

# Required universal baseline, keyed by G category, as numeric id prefixes.
# A matrix row "Q10.1b" normalizes to prefix "10.1" and satisfies the "10.1"
# requirement (we are lenient about the a/b sub-suffixes the rubric split in).
BASELINE: dict[str, tuple[str, ...]] = {
    "G1": ("1.1", "1.2", "1.3", "1.4", "1.5", "1.6"),
    "G2": ("2.1", "2.2", "2.3", "2.4"),
    "G3": ("3.1", "3.2", "3.3", "3.4"),
    "G4": ("4.1", "4.2", "4.3", "4.4"),
    "G5": ("5.1", "5.2", "5.3", "5.4", "5.5", "5.6"),
    "G6": ("6.1", "6.2", "6.3", "6.4", "6.5"),
    "G7": ("7.1", "7.2", "7.3", "7.4", "7.5"),
    "G8": ("8.1", "8.2", "8.3", "8.4", "8.5", "8.6", "8.7", "8.8", "8.9"),
    "G9": ("9.1", "9.2", "9.3", "9.4", "9.5", "9.6"),
    "G10": ("10.1", "10.2", "10.3", "10.4"),
    "G11": ("11.1", "11.2", "11.3"),
    "G12": ("12.1", "12.2", "12.3", "12.4", "12.5"),
    "G13": ("13.1", "13.2", "13.3", "13.4", "13.5", "13.6"),
    "G14": ("14.1", "14.2", "14.3", "14.4"),
    "G15": ("15.1", "15.2"),
    "G16": ("16.1",),
}

# Overlay question ids, keyed by overlay name. (O-core OC.* and O-cost-bearing
# both use the "OC" prefix in the rubric — a known rubric collision; we key by
# overlay name, and cost-bearing coverage is left as a warn-only soft check.)
OVERLAY_QUESTIONS: dict[str, tuple[str, ...]] = {
    "O-core": ("OC.1", "OC.2", "OC.3", "OC.4", "OC.5"),
    "O-domain": ("OD.1", "OD.2", "OD.3", "OD.4", "OD.5"),
    "O-service": ("OS.1", "OS.2", "OS.3", "OS.4", "OS.5"),
    "L-public-api": ("LA.1", "LA.2", "LA.3", "LA.4"),
    "L-data-store": ("LD.1", "LD.2", "LD.3", "LD.4"),
    "L-ui-surface": ("LU.1", "LU.2", "LU.3", "LU.4"),
    "L-edge": ("LE.1", "LE.2", "LE.3", "LE.4", "LE.5", "LE.6", "LE.7", "LE.8", "LE.9", "LE.10"),
}

LAYER_OVERLAY: dict[str, str] = {
    "core": "O-core",
    "domains": "O-domain",
    "services": "O-service",
}

TYPE_OVERLAY: dict[str, str] = {
    "public-api": "L-public-api",
    "data-store": "L-data-store",
    "ui-surface": "L-ui-surface",
    "edge-firmware": "L-edge",
}

# §3.0 declaration enums.
ENUMS: dict[str, set[str]] = {
    "trust_class": {"public-facing", "public-internet", "internal-trusted", "internal-restricted"},
    "module_layer": {"core", "domains", "services", "firmware", "infra", "tooling", "legacy"},
    "slo_maturity": {"L0", "L0-with-soft-notes", "L1", "L2", "L3"},
    "hardrt_maturity": {"N/A", "HardRT-N0", "HardRT-N1", "HardRT-N2", "HardRT-N3"},
    "audit_posture": {"none", "event-log", "structured-audit", "external-siem"},
}
MODULE_TYPE_VALUES: set[str] = {
    "public-api",
    "data-store",
    "ui-surface",
    "edge-firmware",
    "volatile-state",
    "cost-bearing",
    "state-engine",
}

# §3.0 fields required at v1.3 (earlier schema versions required fewer; we only
# hard-require these on docs that declare v1.3).
REQUIRED_DECL_FIELDS_V13: tuple[str, ...] = (
    "trust_class",
    "module_layer",
    "module_type",
    "slo_maturity",
    "audit_posture",
    "external_clients",
    "arch_md_last_verified",
)

# Canonical answer-matrix tokens. Anything starting with these leading glyphs
# is recognized; ⚠️ requires a known subtype or a soft-allowed qualifier.
TODO_SUBTYPES: dict[str, tuple[str, ...]] = {
    # subtype -> keywords its rationale must contain (rules 8-10)
    "TODO-blocked": ("eta", "blocked", "阻塞"),
    "TODO-accepted": ("accept", "acceptable", "revisit", "重新评估", "接受", "重评"),
    "TODO-deferred-until": ("until", "trigger", "触发", "deferred"),
}
SOFT_WARN_QUALIFIERS: set[str] = {"partial", "implicit"}  # tolerated; everything else ⚠️-prefixed warns


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

_DECL_FENCE_RE = re.compile(r"```ya?ml\s*\n(.*?)\n```", re.DOTALL)
_SCHEMA_RE = re.compile(r">\s*Schema:\s*question-set-v([0-9]+(?:\.[0-9]+)?)", re.IGNORECASE)
_SCHEMA_VER_NUM = re.compile(r"v?([0-9]+(?:\.[0-9]+)?)")


@dataclass
class Matrix:
    schema_version: str | None
    rows: list[tuple[str, str, str, str]]  # (q_id, answer, anchor, rationale)
    n_rows: int
    subsectioned: bool


def extract_declaration(text: str) -> tuple[dict | None, str | None]:
    """Return (declaration dict, error). Looks for the first fenced yaml block
    that carries ``module_layer:`` (the §3.0 block), tolerating the ``---``
    document markers the rubric template wraps it in.
    """
    for match in _DECL_FENCE_RE.finditer(text):
        block = match.group(1)
        if "module_layer:" not in block:
            continue
        inner = block.strip()
        # the template wraps fields in --- ... --- inside the yaml fence
        if inner.startswith("---"):
            inner = inner[3:]
        if inner.rstrip().endswith("---"):
            inner = inner.rstrip()[:-3]
        try:
            data = make_yaml().load(inner)
        except Exception as exc:  # noqa: BLE001 - surface any yaml error as a finding
            return None, f"declaration block is not valid yaml: {exc}"
        if not isinstance(data, dict):
            return None, "declaration block did not parse to a mapping"
        return dict(data), None
    return None, None  # no §3.0 block found


def _normalize_qid(cell: str) -> str | None:
    """Pull a canonical question id out of a matrix row's first cell.

    'Q10.1b' -> '10.1'  ;  'Q5.4b' -> '5.4'  ;  'OS.3' -> 'OS.3'  ;  'LE.10' -> 'LE.10'
    Returns None for separator/garbage cells.
    """
    c = cell.strip().strip("`*").strip()
    m = re.match(r"Q?\s*([0-9]+\.[0-9]+)[a-z]?\b", c)
    if m:
        return m.group(1)
    m = re.match(r"\b(O[CDS]|L[ADUE])\.?\s*([0-9]+)\b", c)
    if m:
        return f"{m.group(1)}.{m.group(2)}"
    return None


def extract_matrix(text: str) -> Matrix | None:
    """Parse the terminal ``## Answer matrix`` section."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^#{1,4}\s+Answer matrix\b", line.strip(), re.IGNORECASE):
            start = i
            break
    if start is None:
        return None

    section = lines[start + 1 :]
    schema_version = None
    rows: list[tuple[str, str, str, str]] = []
    subsectioned = False
    for line in section:
        s = line.strip()
        if schema_version is None:
            sm = _SCHEMA_RE.search(line)
            if sm:
                schema_version = sm.group(1)
        if re.match(r"^#{3,4}\s+(Baseline|Overlay)\b", s, re.IGNORECASE):
            subsectioned = True
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        if set("".join(cells)) <= set("-: "):  # separator row
            continue
        qid = _normalize_qid(cells[0])
        if qid is None:
            continue  # header row ("Q | 答 | ...") or non-question row
        answer = cells[1]
        # 4-col schema: | Q | 答 | anchor | rationale | ; 3-col legacy: | Q | 答 | 落点/理由 |
        anchor = cells[2] if len(cells) >= 3 else ""
        rationale = cells[3] if len(cells) >= 4 else ""
        rows.append((qid, answer, anchor, rationale))

    return Matrix(schema_version=schema_version, rows=rows, n_rows=len(rows), subsectioned=subsectioned)


# --------------------------------------------------------------------------
# Rule helpers
# --------------------------------------------------------------------------


def _ver_tuple(v: str | None) -> tuple[int, ...]:
    if not v:
        return (0,)
    return tuple(int(p) for p in v.split("."))


def _heading_numbers(text: str) -> set[str]:
    """Section numbers that begin a heading, e.g. '## 3.1 foo' -> '3.1', '## 0 ...' -> '0'."""
    nums: set[str] = set()
    in_fence = False
    for line in text.splitlines():
        st = line.lstrip()
        if st.startswith("```") or st.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^#{1,6}\s+§?\s*([0-9]+(?:\.[0-9]+)*)", line)
        if m:
            nums.add(m.group(1))
    return nums


def _looks_like_anchor_ref(cell: str) -> bool:
    """True when a matrix anchor cell is *attempting* a section reference
    (``§3.1``, ``#slug``, ``4.2``) rather than carrying inline prose evidence.
    Short categorical/overlay ✅ answers legitimately put their evidence inline;
    we only enforce resolution when a section pointer was actually attempted.
    """
    a = cell.strip()
    if not a or a == "—":
        return False
    if a.startswith("§") or a.startswith("#"):
        return True
    return re.match(r"^[0-9]+(?:\.[0-9]+)*\b", a) is not None


def _anchor_resolves(anchor_cell: str, doc_anchors: set[str], heading_nums: set[str]) -> bool:
    """A ✅ row's anchor is satisfied by a GitHub slug match, a §N.M section
    number whose heading exists, or a lax CJK containment fallback."""
    a = anchor_cell.strip()
    if not a or a == "—":
        return False
    # §N.M / N.M symbolic ref
    m = re.search(r"§?\s*([0-9]+(?:\.[0-9]+)*)", a)
    if m and m.group(1) in heading_nums:
        return True
    # github slug
    if slugify(a) in doc_anchors:
        return True
    # lax: any heading-number token present
    for num in heading_nums:
        if re.search(rf"§?\b{re.escape(num)}\b", a):
            return True
    return False


# --------------------------------------------------------------------------
# The rule engine
# --------------------------------------------------------------------------


def grade_module(readme_path: Path, arch_root: Path, today: date | None = None) -> list[Finding]:
    """Run the §6.2 rubric lint over one module README.md.

    ``today`` is injectable so the >90d freshness check (rule 16) is testable
    without depending on the wall clock.
    """
    findings: list[Finding] = []
    loc = readme_path.relative_to(arch_root).as_posix()
    text = readme_path.read_text(encoding="utf-8")

    decl, decl_err = extract_declaration(text)
    matrix = extract_matrix(text)

    # ---- Rule: §3.0 declaration block present (1) -------------------------
    if decl is None:
        findings.append(
            Finding(
                severity="error",
                code="missing_declaration_block",
                location=f"{loc} -> §3.0",
                detail=decl_err or "no §3.0 module declaration block (a fenced yaml with module_layer:) found",
                fix="add the §3.0 declaration block per question-set-v1.3 §3.0",
            )
        )

    # ---- Rule: answer matrix present (2) ----------------------------------
    if matrix is None:
        findings.append(
            Finding(
                severity="error",
                code="missing_answer_matrix",
                location=f"{loc} -> ## Answer matrix",
                detail="no terminal '## Answer matrix' section found",
                fix="append an '## Answer matrix' mapping every required question per §6",
            )
        )

    # If neither core artifact exists, this is a legacy/4-tile or empty doc;
    # the two findings above say enough — stop before version-specific rules.
    if decl is None and matrix is None:
        return findings

    declared_ver = matrix.schema_version if matrix else None

    # ---- Rule: schema header present + version (3, 6) ---------------------
    if matrix is not None and declared_ver is None:
        findings.append(
            Finding(
                severity="warn",
                code="missing_schema_header",
                location=f"{loc} -> ## Answer matrix",
                detail="answer matrix has no '> Schema: question-set-vX.Y' header",
                fix="add '> Schema: question-set-v1.3' under the Answer matrix heading",
            )
        )
    if declared_ver is not None and _ver_tuple(declared_ver) < (1, 3):
        findings.append(
            Finding(
                severity="warn",
                code="schema_version_outdated",
                location=f"{loc} -> ## Answer matrix",
                detail=f"declares question-set-v{declared_ver}; current rubric is v1.3 "
                f"(full baseline-coverage check is skipped until upgraded)",
                fix="re-grade against v1.3: renumber rows + add v1.2/v1.3 questions, set '> Schema: question-set-v1.3'",
            )
        )

    # ---- §3.0 field/enum checks (version-agnostic where possible) ---------
    if decl is not None:
        findings.extend(_check_declaration(decl, loc, declared_ver, today))

    # ---- Answer-matrix content checks -------------------------------------
    if matrix is not None:
        findings.extend(_check_matrix_tokens(matrix, loc))
        findings.extend(_check_matrix_anchors(matrix, text, loc))
        # Rule 18: >40 rows must be G-subsectioned
        if matrix.n_rows > 40 and not matrix.subsectioned:
            findings.append(
                Finding(
                    severity="warn",
                    code="matrix_not_subsectioned",
                    location=f"{loc} -> ## Answer matrix",
                    detail=f"{matrix.n_rows} rows but not grouped into '### Baseline G..' / '### Overlay ..' subtables",
                    fix="split the matrix by G category once it exceeds 40 rows (§6.2 rule 18)",
                )
            )

    # ---- Rule 4/5/6: coverage — only meaningful at v1.3 -------------------
    if matrix is not None and _ver_tuple(declared_ver) >= (1, 3):
        findings.extend(_check_coverage(matrix, decl, loc))
        # ---- Rules 11b/12/14/15: declaration ↔ matrix fold consistency ----
        findings.extend(_check_fold_consistency(decl, matrix, loc))

    return findings


def _check_declaration(decl: dict, loc: str, declared_ver: str | None, today: date | None = None) -> list[Finding]:
    findings: list[Finding] = []

    # required fields (hard-require only at v1.3)
    if _ver_tuple(declared_ver) >= (1, 3):
        for field in REQUIRED_DECL_FIELDS_V13:
            if field not in decl or decl[field] in (None, ""):
                findings.append(
                    Finding(
                        severity="error",
                        code="declaration_field_missing",
                        location=f"{loc} -> §3.0 {field}",
                        detail=f"required §3.0 field '{field}' is missing or empty",
                        fix=f"add '{field}:' to the §3.0 declaration block",
                    )
                )

    # enum validation (always — catches the real drift in retrofit docs)
    for field, allowed in ENUMS.items():
        if field in decl and decl[field] not in (None, ""):
            val = str(decl[field]).strip()
            if val not in allowed:
                findings.append(
                    Finding(
                        severity="error",
                        code="declaration_enum_invalid",
                        location=f"{loc} -> §3.0 {field}",
                        detail=f"'{field}: {val}' is not one of {sorted(allowed)}",
                        fix=f"set {field} to a valid value",
                    )
                )

    # module_type multi-select validation
    mtypes = decl.get("module_type")
    if isinstance(mtypes, list):
        for mt in mtypes:
            if str(mt).strip() not in MODULE_TYPE_VALUES:
                findings.append(
                    Finding(
                        severity="warn",
                        code="declaration_module_type_unknown",
                        location=f"{loc} -> §3.0 module_type",
                        detail=f"module_type '{mt}' is not a recognized type overlay trigger",
                        fix=f"use one of {sorted(MODULE_TYPE_VALUES)} or remove it",
                    )
                )

    # external_clients must be an int count
    if "external_clients" in decl:
        ec = decl["external_clients"]
        if not isinstance(ec, int):
            findings.append(
                Finding(
                    severity="warn",
                    code="declaration_external_clients_not_int",
                    location=f"{loc} -> §3.0 external_clients",
                    detail=f"external_clients is {ec!r}; rubric specifies an integer count (0 = internal-only)",
                    fix="set external_clients to an integer (e.g. 0, 3)",
                )
            )

    # arch_md_last_verified freshness (rule 16)
    amlv = decl.get("arch_md_last_verified")
    if amlv is not None:
        s = str(amlv)
        if re.match(r"^\d{4}-\d{2}-\d{2}$", s) is None:
            findings.append(
                Finding(
                    severity="warn",
                    code="declaration_date_malformed",
                    location=f"{loc} -> §3.0 arch_md_last_verified",
                    detail=f"arch_md_last_verified '{amlv}' is not YYYY-MM-DD",
                    fix="use an ISO date so freshness (>90d) can be checked",
                )
            )
        else:
            try:
                age = ((today or date.today()) - date.fromisoformat(s)).days
            except ValueError:
                age = None
            if age is not None and age > 90:
                findings.append(
                    Finding(
                        severity="warn",
                        code="arch_md_stale",
                        location=f"{loc} -> §3.0 arch_md_last_verified",
                        detail=f"arch_md_last_verified {s} is {age} days old (>90); Q14.4 freshness lint",
                        fix="re-read the module against current code, then bump arch_md_last_verified to today",
                    )
                )

    return findings


def _classify_answer(answer: str) -> tuple[str, str | None]:
    """Return (kind, subtype). kind in {ok, ok_folded, todo, todo_bare, nonstandard, na, absent}."""
    a = answer.strip()
    if a.startswith("✅"):
        if "folded" in a.lower():
            return "ok_folded", None
        return "ok", None
    if a.startswith("❌"):
        return "absent", None
    if a.upper().startswith("N/A"):
        return "na", None
    if a.startswith("⚠️"):
        rest = a[len("⚠️") :].strip()
        for sub in TODO_SUBTYPES:
            if rest.startswith(sub):
                return "todo", sub
        if rest.startswith("TODO") or rest == "TODO":
            return "todo_bare", None
        first = rest.split()[0].rstrip("：:").lower() if rest else ""
        if first in SOFT_WARN_QUALIFIERS:
            return "ok", None
        return "nonstandard", None
    return "nonstandard", None


def _check_matrix_tokens(matrix: Matrix, loc: str) -> list[Finding]:
    findings: list[Finding] = []
    for qid, answer, anchor, rationale in matrix.rows:
        rest = f"{anchor} {rationale}"
        kind, subtype = _classify_answer(answer)
        if kind == "todo_bare":
            findings.append(
                Finding(
                    severity="warn",
                    code="todo_bare",
                    location=f"{loc} -> Q{qid}",
                    detail="bare '⚠️ TODO' — must be upgraded to TODO-blocked / TODO-accepted / TODO-deferred-until",
                    fix="give the TODO a subtype + rationale (§6.2 rules 8-10)",
                )
            )
        elif kind == "nonstandard":
            findings.append(
                Finding(
                    severity="warn",
                    code="answer_token_nonstandard",
                    location=f"{loc} -> Q{qid}",
                    detail=f"answer token {answer!r} is not a recognized §6.2 value",
                    fix="use ✅ / ✅ (folded) / ⚠️ TODO-{blocked,accepted,deferred-until} / N/A / ❌",
                )
            )
        elif kind == "todo" and subtype is not None:
            needed = TODO_SUBTYPES[subtype]
            # look in the rationale/anchor only — the subtype name itself
            # (e.g. "TODO-blocked") must not satisfy its own keyword check.
            blob = rest.lower()
            if not any(kw.lower() in blob for kw in needed):
                findings.append(
                    Finding(
                        severity="warn",
                        code="todo_rationale_incomplete",
                        location=f"{loc} -> Q{qid}",
                        detail=f"{subtype} rationale should contain one of {list(needed)}",
                        fix=f"state the {subtype.split('-', 1)[1]} condition in the rationale column",
                    )
                )
        elif kind == "na":
            # rationale may live in the answer cell itself (e.g. "N/A (slo_maturity=L0)")
            # or in the anchor/rationale columns.
            a = answer.strip()
            answer_tail = a[len("N/A") :].strip(" ()（）") if a.upper().startswith("N/A") else ""
            blob = f"{answer_tail} {anchor} {rationale}".replace("—", "").strip()
            if not blob:
                findings.append(
                    Finding(
                        severity="warn",
                        code="na_missing_rationale",
                        location=f"{loc} -> Q{qid}",
                        detail="N/A row has no rationale (why does the question not apply?)",
                        fix="explain why the question does not apply (§6.2 rule 11)",
                    )
                )
    return findings


def _check_matrix_anchors(matrix: Matrix, text: str, loc: str) -> list[Finding]:
    findings: list[Finding] = []
    # collect heading slugs directly from text (topology.extract_anchors wants a path)
    doc_anchors: set[str] = set()
    in_fence = False
    for line in text.splitlines():
        st = line.lstrip()
        if st.startswith("```") or st.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        hm = re.match(r"^#+\s+(.*?)\s*$", line)
        if hm:
            doc_anchors.add(slugify(hm.group(1)))
    heading_nums = _heading_numbers(text)

    for qid, answer, anchor, _rationale in matrix.rows:
        kind, _ = _classify_answer(answer)
        if kind != "ok":  # only bare ✅ requires an anchor; ✅ (folded) is exempt
            continue
        if not _looks_like_anchor_ref(anchor):
            continue  # inline-prose evidence on a categorical ✅ — not a broken section ref
        if not _anchor_resolves(anchor, doc_anchors, heading_nums):
            findings.append(
                Finding(
                    severity="warn",
                    code="checkmark_anchor_unresolved",
                    location=f"{loc} -> Q{qid}",
                    detail=f"✅ row references section {anchor!r} but no matching §N.M heading / slug was found",
                    fix="point the anchor at a real section (§N.M or a heading slug), or change the answer",
                )
            )
    return findings


def _check_coverage(matrix: Matrix, decl: dict | None, loc: str) -> list[Finding]:
    findings: list[Finding] = []
    present = {row[0] for row in matrix.rows}

    # baseline G1-G16 (rule 4)
    for g, qids in BASELINE.items():
        missing = [q for q in qids if q not in present]
        if missing:
            findings.append(
                Finding(
                    severity="error",
                    code="baseline_question_missing",
                    location=f"{loc} -> {g}",
                    detail=f"answer matrix is missing required baseline rows: {', '.join('Q' + m for m in missing)}",
                    fix=f"add a row for each missing {g} question (✅ / TODO / N/A) — §6.2 rule 4",
                )
            )

    # overlays (rules 5, 6): from module_layer + module_type + overlays_applied
    required_overlays: set[str] = set()
    if decl:
        layer = str(decl.get("module_layer", "")).strip()
        if layer in LAYER_OVERLAY:
            required_overlays.add(LAYER_OVERLAY[layer])
        mtypes = decl.get("module_type") or []
        if isinstance(mtypes, list):
            for mt in mtypes:
                ov = TYPE_OVERLAY.get(str(mt).strip())
                if ov:
                    required_overlays.add(ov)
        applied = decl.get("overlays_applied") or []
        if isinstance(applied, list):
            for ov in applied:
                ovs = str(ov).strip()
                if ovs in OVERLAY_QUESTIONS:
                    required_overlays.add(ovs)

    for ov in sorted(required_overlays):
        qids = OVERLAY_QUESTIONS.get(ov, ())
        missing = [q for q in qids if q not in present]
        if missing:
            findings.append(
                Finding(
                    severity="error",
                    code="overlay_question_missing",
                    location=f"{loc} -> {ov}",
                    detail=f"overlay {ov} declared but missing rows: {', '.join(missing)}",
                    fix=f"add the {ov} overlay rows, or drop the overlay if it does not apply — §6.2 rules 5-6",
                )
            )

    return findings


# --------------------------------------------------------------------------
# Fold consistency: §3.0 declaration ↔ answer matrix (§6.2 rules 11b/12/14/15)
# --------------------------------------------------------------------------

# Each fold rule catches a CONTRADICTION: §3.0 declares a concern folded away
# (no SLO / no audit / no external clients), but a matrix row answers it
# substantively anyway — the kind of self-inconsistency simple per-row checks
# miss. Only a bare ✅ (kind == "ok") counts as "substantive"; folded / N/A /
# ❌ / TODO answers are consistent with a fold and never trip these.

# §3.0 fields whose value a stale N/A rationale might still quote (rule 11b).
_FOLD_KEYS = ("trust_class", "slo_maturity", "audit_posture", "module_layer")
_FOLD_KV_RE = re.compile(r"(trust_class|slo_maturity|audit_posture|module_layer)\s*=\s*([\w./-]+)")


def _check_fold_consistency(decl: dict | None, matrix: Matrix, loc: str) -> list[Finding]:
    findings: list[Finding] = []
    if not decl:
        return findings

    first: dict[str, tuple[str, str, str]] = {}
    for qid, answer, anchor, rationale in matrix.rows:
        first.setdefault(qid, (answer, anchor, rationale))

    def substantive(qid: str) -> bool:
        r = first.get(qid)
        return r is not None and _classify_answer(r[0])[0] == "ok"

    # Rule 12 — slo_maturity ↔ G8
    slo = str(decl.get("slo_maturity", "")).strip()
    if slo == "L0":
        for q in ("8.3", "8.4", "8.5"):
            if substantive(q):
                findings.append(
                    Finding(
                        severity="warn",
                        code="fold_inconsistent_slo",
                        location=f"{loc} -> Q{q}",
                        detail=f"slo_maturity=L0 declares no SLI/SLO, but Q{q} answers a substantive ✅",
                        fix=f"fold Q{q} to 'N/A (slo_maturity=L0)', or raise slo_maturity to match reality",
                    )
                )
    elif slo == "L0-with-soft-notes":
        r = first.get("8.6")
        if r is not None:
            kind, _ = _classify_answer(r[0])
            note = f"{r[0]} {r[1]} {r[2]}".replace("—", "").strip()
            if kind in ("ok_folded", "na") or len(note) < 8:
                findings.append(
                    Finding(
                        severity="warn",
                        code="fold_missing_soft_note",
                        location=f"{loc} -> Q8.6",
                        detail="slo_maturity=L0-with-soft-notes requires a qualitative latency observation at Q8.6",
                        fix="add a soft latency note (e.g. 'sub-ms on target device') at Q8.6, or set slo_maturity=L0",
                    )
                )

    # Rule 14 — audit_posture none ↔ Q10.3
    if str(decl.get("audit_posture", "")).strip() == "none" and substantive("10.3"):
        findings.append(
            Finding(
                severity="warn",
                code="fold_inconsistent_audit",
                location=f"{loc} -> Q10.3",
                detail="audit_posture=none, but Q10.3 answers a substantive ✅ (claims audit logging exists)",
                fix="fold Q10.3 to '✅ (folded)' / 'N/A (audit_posture=none)', or set audit_posture to match",
            )
        )

    # Rule 15 — external_clients=0 + L-public-api ↔ LA.*
    overlays = {str(o).strip() for o in (decl.get("overlays_applied") or [])}
    mtypes = {str(m).strip() for m in (decl.get("module_type") or [])}
    has_public_api = "L-public-api" in overlays or "public-api" in mtypes
    if decl.get("external_clients") == 0 and has_public_api:
        for q in ("LA.1", "LA.2", "LA.3", "LA.4"):
            if substantive(q):
                findings.append(
                    Finding(
                        severity="warn",
                        code="fold_inconsistent_public_api",
                        location=f"{loc} -> {q}",
                        detail=f"external_clients=0 + L-public-api folds {q} to lockstep-internal, "
                        f"but it answers a substantive ✅",
                        fix=f"fold {q} to '✅ (folded)' (lockstep-internal), or set external_clients>0",
                    )
                )

    # Rule 11b — N/A rationale ↔ §3.0 alignment (stale fold rationale)
    for qid, answer, anchor, rationale in matrix.rows:
        if _classify_answer(answer)[0] != "na":
            continue
        for m in _FOLD_KV_RE.finditer(f"{answer} {anchor} {rationale}"):
            key, val = m.group(1), m.group(2).rstrip(".,;")
            actual = str(decl.get(key, "")).strip()
            # Prefix-compatible: a rationale abbreviating "L0" for a §3.0
            # "L0-with-soft-notes" (same tier) is fine; only a cross-tier
            # mismatch (L0 vs L1, internal-trusted vs internal-restricted) is stale.
            compatible = not actual or actual == val or actual.startswith(val) or val.startswith(actual)
            if key in _FOLD_KEYS and not compatible:
                findings.append(
                    Finding(
                        severity="warn",
                        code="fold_rationale_stale",
                        location=f"{loc} -> Q{qid}",
                        detail=f"N/A rationale cites {key}={val} but §3.0 declares {key}={actual}",
                        fix=f"update the rationale to match §3.0 ({key}={actual})",
                    )
                )

    return findings


# --------------------------------------------------------------------------
# Tree-level entry point
# --------------------------------------------------------------------------


def find_readme_modules(arch_root: Path) -> list[Path]:
    """Every ``arch/<...>/README.md`` except the arch-root README itself."""
    out: list[Path] = []
    for p in sorted(arch_root.rglob("README.md")):
        if p.parent == arch_root:
            continue
        out.append(p)
    return out


def legacy_module_findings(arch_root: Path) -> list[Finding]:
    """Warn on legacy 4-tile modules (section files, no README.md).

    The rubric grader can only grade single-README v1.3 modules; a 4-tile
    module is invisible to it. Surface those during a ``--rubric`` run so they
    don't silently escape doctrine grading.
    """
    from ova.fs_scan import scan_modules

    findings: list[Finding] = []
    for module in scan_modules(arch_root):
        if not module.has_readme and module.sections:
            findings.append(
                Finding(
                    severity="warn",
                    code="legacy_4tile_module",
                    location=module.id,
                    detail=(
                        f"module {module.id} uses the deprecated 4-tile shape "
                        f"({', '.join(module.sections)}) — --rubric cannot grade it"
                    ),
                    fix=f"migrate arch/{module.id}/ to a single README.md (§3.0 block + narrative + answer matrix)",
                )
            )
    return findings


def grade_tree(arch_root: Path) -> list[Finding]:
    """Grade every v1.3 README module and flag every legacy 4-tile module."""
    findings: list[Finding] = []
    for readme in find_readme_modules(arch_root):
        findings.extend(grade_module(readme, arch_root))
    findings.extend(legacy_module_findings(arch_root))
    return findings
