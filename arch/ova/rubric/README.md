# rubric · question-set-v1.3 §6.2 grader (`ova check --rubric`)

## 3.0 Module declaration block

```yaml
---
trust_class: internal-trusted
module_layer: tooling
module_type: []
overlays_applied: []
responsibility_delegation:
  cli-plumbing: arch/ova/README.md
  finding-render: arch/ova/commands/README.md
  arch-link-validation: arch/ova/commands/README.md
slo_maturity: L0
hardrt_maturity: N/A
audit_posture: none
external_clients: 0
arch_md_last_verified: 2026-06-21
---
```

> Parent tool: [`../README.md`](../README.md) — `ova`, the architecture-as-md CLI.
> Spec this module implements: [`arch/question-set-v1.3.md`](../../question-set-v1.3.md) §6.2.
> Reuses the [`Finding`](../README.md) dataclass from `ova check` so both
> surfaces render through one renderer.

---

## 0 Identity

`ova.rubric` is the **doctrine grader**: the machine half of the
question-set-v1.3 contract. `ova check` (structural) validates the *plumbing*
of an `arch/` tree — that the right files exist and that links / anchors /
index entries resolve. It deliberately does **not** look at whether a module
README actually *answers the rubric*. That gap is the whole intellectual core
of open-vibe-architecture: [`arch/question-set-v1.3.md`](../../question-set-v1.3.md)
defines ~54 baseline questions + overlays that every module README must answer
via a §3.0 declaration block + a terminal `## Answer matrix`. Until this module
existed, that contract was enforced only by agent discipline.

`rubric` parses that pair and runs the §6.2 rule set over it, emitting the same
`Finding` objects `ova check` already produces — so a `--rubric` run renders one
unified report. It is the source code at `ova/src/ova/rubric.py` (829 lines, one
file, no submodules).

The grading entry points are three pure functions:

- `grade_module(readme_path, arch_root, today=None)` — grade one README.
- `grade_tree(arch_root)` — grade every `<module>/README.md` + flag every
  legacy 4-tile module.
- `legacy_module_findings(arch_root)` — the 4-tile detector on its own.

---

## 1 Why a separate module (not part of `ova check`)

`rubric` is promoted to its own module — distinct from the [`commands/check`](../README.md)
plumbing — for one reason: **it evolves on a different clock**. `ova check`'s
rules track the *shape* of an `arch/` tree (folders, index.yaml, link graph),
which is stable. `rubric`'s rules track the *question-set spec*, which is a
living document: v1.1 → v1.2 → v1.3 each added questions, §3.0 fields, fold
rules, and the 18 §6.2 lint checks. Coupling the two would mean every spec bump
churns the structural validator.

So `rubric` is wired in as an *additive* surface:

1. `ova check` runs its structural findings (always).
2. With `--rubric`, [`cli.py`](../README.md) calls `rubric.grade_tree(root)`,
   concatenates the findings, and escalates the exit code to 1 if any rubric
   finding is error-severity.

The two never share rule logic; they share only the `Finding` dataclass and the
renderer. This is a deliberate one-way dependency: `rubric` imports
`from ova.commands.check import Finding`, never the reverse.

---

## 2 Design axioms

The grader's behavior is governed by five numbered axioms. Every rule below
traces back to one of them.

### 2.1 Schema-version-awareness over a flood of false positives

A README that declares `> Schema: question-set-v1` predates most v1.3 question
ids. Grading it against the full v1.3 baseline would emit dozens of "missing
Q10.1b" findings that are *correct but useless* — the doc was written to an
older contract. So `rubric` reads the matrix's `> Schema:` header, and when it
is older than v1.3 it emits **one** `schema_version_outdated` upgrade warning and
runs only the version-agnostic checks (declaration enums, answer-token validity,
anchor resolution). Full baseline coverage is enforced *only* on docs that
declare v1.3. (Source: `_ver_tuple` gate at `grade_module`; see §4.)

### 2.2 A fold is consistency, not absence

§3.0 lets a module declare a concern folded away (no SLO, no audit, no external
clients). The grader does not merely *accept* a fold — it cross-checks that the
matrix does not then answer the folded question substantively anyway. That
self-contradiction (declare `audit_posture: none`, then claim a real audit-log
✅) is exactly what a per-row check misses. Fold-consistency (§6.2 rules
11b/12/14/15) is the grader's highest-value layer.

### 2.3 Only a bare ✅ is "substantive"

For every fold rule, the trigger is a row that answers a *bare* `✅` (parser
`kind == "ok"`). `✅ (folded)`, `N/A`, `❌`, and `⚠️ TODO` are all consistent
with a fold and never trip a fold rule. This makes folding monotone: writing the
canonical folded token can never *create* a finding.

### 2.4 Anchors are enforced only when attempted

A bare `✅` should point at a real section. But a short categorical / overlay ✅
legitimately carries its evidence *inline* (`✅ deterministic given fixed
inputs`). So `_looks_like_anchor_ref` only enforces resolution when the anchor
cell is *attempting* a section pointer (`§N.M`, `#slug`, `4.2`); inline prose is
left alone. `✅ (folded)` rows are exempt entirely.

### 2.5 README discovery, not section-file scan

A v1.3 module is a folder with a single `README.md`, invisible to
`fs_scan.scan_modules` (which knows the legacy 4-tile section files). So
`find_readme_modules` walks for `README.md` directly, skipping the arch-root
README. The legacy 4-tile detector runs *alongside* — surfacing modules the
grader structurally cannot grade so they don't silently escape doctrine.

---

## 3 Decisions

| decision | choice | rationale | reversibility |
|---|---|---|---|
| Where coverage is enforced | only on `> Schema: ≥ v1.3` | §2.1 — older docs get one upgrade nudge, not a flood | two-way (raise/lower the gate) |
| Fold = contradiction check | flag substantive ✅ against a declared fold | §2.2 — catches self-inconsistency per-row checks miss | two-way (add fold rules per §3.0 field) |
| What counts as substantive | bare `✅` only (`kind=="ok"`) | §2.3 — folding stays monotone | one-way-ish (loosening would make folds noisy) |
| `a/b` sub-suffix handling | `Q10.1b` normalizes to prefix `10.1` | rubric split questions a/b; lenient so one row can satisfy the prefix | two-way |
| Findings shape | reuse `ova check`'s `Finding` | one renderer, one report | one-way (decoupling would fork render) |
| Deferred rules 13 / 17 | not implemented (see §13.3) | path-existence + Q14.4a column lint need a git/table parser this module doesn't own yet | two-way (add later) |
| Overlay `OC` prefix collision | key overlays by name, leave O-cost-bearing warn-only | the rubric reuses `OC.*` for both O-core and O-cost-bearing | two-way |

Linear / spec linkage: every rule id below maps to a numbered check in
[`arch/question-set-v1.3.md`](../../question-set-v1.3.md) §6.2 (rules 1-18).

---

## 4 Structure

### 4.1 File topology

```text
ova/src/ova/rubric.py            (single 829-line module)
├── catalogs
│   ├── BASELINE              dict[G → (qid prefixes)]  — the G1-G16 requirement
│   ├── OVERLAY_QUESTIONS     dict[overlay → (qids)]
│   ├── LAYER_OVERLAY / TYPE_OVERLAY  layer/type → overlay name
│   ├── ENUMS                 §3.0 enum value sets
│   ├── MODULE_TYPE_VALUES    valid module_type multi-select values
│   ├── REQUIRED_DECL_FIELDS_V13   hard-required §3.0 fields at v1.3
│   └── TODO_SUBTYPES / SOFT_WARN_QUALIFIERS  answer-token vocab
├── parsing
│   ├── extract_declaration(text)  → (decl dict | None, error)
│   ├── extract_matrix(text)       → Matrix | None
│   ├── _normalize_qid(cell)       'Q10.1b' → '10.1'
│   └── Matrix dataclass           schema_version, rows, n_rows, subsectioned
├── rule helpers
│   ├── _ver_tuple / _heading_numbers / _looks_like_anchor_ref / _anchor_resolves
│   └── _classify_answer(answer)   → (kind, subtype)
├── the rule engine
│   ├── grade_module(...)          orchestrates all rules over one README
│   ├── _check_declaration(...)    §3.0 fields + enums + freshness
│   ├── _check_matrix_tokens(...)  token validity, TODO/N-A rationale
│   ├── _check_matrix_anchors(...) bare-✅ anchor resolution
│   ├── _check_coverage(...)       baseline + overlay coverage
│   └── _check_fold_consistency(...)  rules 11b/12/14/15
└── tree-level
    ├── find_readme_modules(arch_root)
    ├── legacy_module_findings(arch_root)
    └── grade_tree(arch_root)
```

### 4.2 Layer

`module_layer: tooling`. This is Python tooling (the `ova` CLI), not a
`core/domains/services` runtime module, so it applies no layer overlay. Layer
discipline: `rubric` may import `ova.commands.check.Finding`, `ova.topology`,
`ova.yaml_io`, and lazily `ova.fs_scan` (inside `legacy_module_findings`); it
must **not** be imported by `commands/check.py` (one-way dependency, §1).

### 4.3 Target + on-disk artifact

| component | file | callable / symbol |
|---|---|---|
| catalogs (BASELINE / ENUMS / …) | `ova/src/ova/rubric.py` | module constants |
| `Matrix` | `ova/src/ova/rubric.py` | dataclass |
| declaration / matrix parsers | `ova/src/ova/rubric.py` | `extract_declaration` / `extract_matrix` |
| rule engine | `ova/src/ova/rubric.py` | `grade_module` + `_check_*` |
| tree entry | `ova/src/ova/rubric.py` | `grade_tree` |
| `--rubric` wiring | `ova/src/ova/cli.py` | `check()` command |
| tests + mutation suite | `ova/tests/test_rubric.py` | pytest |

### 4.4 Platform select() matrix

N/A — pure Python, no platform-conditional code.

---

## 5 Runtime topology

### 5.1 Processes

Zero standalone processes. `rubric` is a library of pure functions invoked
in-process by the `ova check` CLI command; it has no process of its own.

### 5.2 Why no process split

A grader is a synchronous, filesystem-read-only transform from a README to a
list of findings. There is nothing to isolate, scale, or supervise — running it
as anything but in-process library calls would add cost with zero benefit.

### 5.3 Threads / async tasks

Single-threaded, synchronous. No threads, no async, no spawned tasks. Each
`grade_module` call reads one file (`readme_path.read_text`) and returns; `today`
is an injected parameter so the freshness check is deterministic in tests.

### 5.4 Scheduling model

Single-axis categorical: `cooperative` — plain synchronous function calls driven
by the `ova check` command's control flow. No runtime, no executor.

### 5.5 Startup order

No startup. `grade_tree` is called once per `ova check --rubric` invocation:
`find_readme_modules` enumerates READMEs → `grade_module` runs each → findings
are concatenated → `legacy_module_findings` appends 4-tile warnings → the list
returns to `cli.py`.

### 5.6 Shutdown path

No shutdown path: the functions return and the CLI process exits. No graceful /
SIGKILL distinction applies (nothing is held open; the single `read_text` handle
closes on return). No in-flight state to lose.

---

## 6 Communication

### 6.1 Cross-process transport

None. No transport — in-process Python calls only.

### 6.2 In-process communication

Direct function calls + return values. No channels, no queues, no shared
mutable state — every helper takes its inputs as arguments and returns a fresh
`list[Finding]`. The catalog dicts (`BASELINE`, `ENUMS`, …) are read-only module
constants shared by reference.

### 6.3 Queue capacity / overflow

N/A — no queues.

### 6.4 Backpressure

N/A — synchronous; the caller blocks until grading returns.

### 6.5 Serialization version compatibility (current state)

The "wire" `rubric` consumes is the §6.2 spec contract, pinned by the
`> Schema: question-set-vX.Y` header it parses. Current pin: **v1.3**. The grader
is forward-tolerant of older schema headers (§2.1: down-tiers to version-agnostic
checks). It does not yet know any schema *newer* than v1.3 — a future v1.4 doc
would still be graded against v1.3 baselines until the catalogs are bumped. Wire
*evolution* (adding v1.4 questions) is tracked in §13.

---

## 7 State & persistence

### 7.1 Stateful components

None. The grader holds no state across calls. Every input (README text, today's
date) is passed in; every output is a freshly built list.

### 7.2 Persistence strategy

`volatile-only` — findings exist only as return values in the caller's memory
for the duration of one `ova check` run; nothing is written to disk by this
module. (Persisting state via `index.yaml` etc. is the CLI's job, not the
grader's.)

### 7.3 Restart recovery

N/A — no persisted state, nothing to recover. Re-running `ova check --rubric`
re-derives every finding from the READMEs on disk.

### 7.4 Multi-writer consistency

N/A — no shared writable state; each `grade_module` call is independent and
side-effect-free (single in-process caller).

### 7.5 Backup / recovery

N/A — no data owned; the READMEs it reads are the source of truth and are version
controlled separately.

---

## 8 Quality goals & SLOs

### 8.1 Top-3 quality priorities

1. **Correctness** — a rule must fire on the real defect and **not** on the
   conformant fixture (the mutation suite enforces exactly this, §13.2).
2. **Low false-positive rate** — §2.1 (schema-awareness) + §2.4 (anchors only
   when attempted) exist to keep the grader from crying wolf, since a noisy
   grader gets ignored.
3. **Maintainability** — one file, pure functions, catalog-driven, so a spec
   bump is a data edit not a control-flow rewrite.

### 8.2 SLO maturity

`slo_maturity: L0`. This is a synchronous local-dev lint with no service SLI /
SLO. It runs in milliseconds over a small `arch/` tree; there is no latency or
availability target to commit to.

### 8.6 Latency (qualitative)

Whole-tree grading is bounded by file I/O over a handful of READMEs and regex
passes over each — effectively instant (sub-100ms on the ova repo). Not measured
or committed as an SLO (L0).

### 8.7 Throughput

One `ova check --rubric` invocation per developer action; no sustained
throughput concern.

### 8.8 Resource budget

Memory is bounded by the largest README text plus its findings list — kilobytes.
No long-lived allocation.

### 8.9 Hot path

The per-row passes in `_check_matrix_tokens` / `_check_matrix_anchors` /
`_check_fold_consistency` dominate, all O(rows). The anchor pass pre-computes the
heading-slug set once per README. Measured behaviorally by `test_rubric.py`, not
by a perf harness.

---

## 9 Failure & resilience

### 9.1 Failure radius

A bug in `rubric` mis-grades a README (false finding or missed defect). Radius is
the `ova check --rubric` report; no production runtime is affected. Not a SPOF —
structural `ova check` runs independently and is unaffected.

### 9.2 Restart policy

N/A — no process; the CLI is re-invoked by the developer / CI on demand. Restart
is "run the command again".

### 9.3 Resilience patterns

| pattern | used | how |
|---|---|---|
| timeout | ❌ | synchronous, bounded by tiny file I/O |
| retry | ❌ | deterministic; a re-run gives the same result |
| circuit breaker / bulkhead / rate-limit | ❌ | N/A for a local lint |
| fallback | ✅ | malformed YAML in §3.0 → one `missing_declaration_block` finding, not a crash; older schema → version-agnostic checks |

### 9.4 Error propagation boundary

YAML parse errors in the declaration block are caught and surfaced as a
`Finding` (`extract_declaration` returns `(None, error)`), never raised. A README
missing both §3.0 and the matrix returns the two "missing core artifact"
findings and stops before version-specific rules. The grader is designed never
to throw on a malformed README — it reports.

### 9.5 Avalanche protection

N/A — no load, no concurrency, no cascade surface.

### 9.6 Disaster recovery

N/A — stateless local tool; no cross-AZ / cross-region concern.

---

## 10 Security & privacy

### 10.1 Network / RPC auth & encryption posture

`posture: open-trusted-LAN` (degenerate) — the grader makes no network calls and
exposes no RPC surface. It reads local files inside `arch/` only.

### 10.1b Code-update integrity posture

N/A — `rubric` is not firmware / OTA / plugin-loadable; it ships as part of the
`ova` Python package and has no independent update channel of its own (supply-
chain integrity for the package is a repo / packaging concern).

### 10.2 Data classification

Public / internal source text only — architecture markdown. No PII, no secrets;
the grader reads READMEs and emits findings about them.

### 10.3 Audit log

`audit_posture: none` — a local lint records nothing. Findings are transient
stdout.

### 10.4 Threat model

Delegated to the repo governance file ([`arch/governance.md`](../../governance.md)).
The grader's own surface is narrow: it parses untrusted-but-local markdown with
bounded regexes and a round-trip YAML loader; a malformed README yields findings,
not code execution.

---

## 11 Configuration & observability

### 11.1 Configuration source

No config file. The only inputs are the `--rubric` flag on `ova check`
([`cli.py`](../README.md)) and the injectable `today` parameter (tests only). All
thresholds (the >90d freshness window, the >40-row subsection trigger) are
constants in source.

### 11.2 Startup-fixed vs runtime-mutable

N/A — no configuration to mutate; behavior is fully determined by the README
inputs + the source-level catalogs.

### 11.3 Observability stack

| item | present / absent | note |
|---|---|---|
| logging-level | absent | replaced-by-X: findings *are* the output; no separate log stream |
| metrics | absent | gap accepted — a local lint has no metrics surface |
| traces | absent | gap accepted — synchronous single call |
| health-endpoint | absent | no process, no endpoint |
| structured-error-events | ✅ | every problem is a structured `Finding(severity, code, location, detail, fix)` — machine-actionable by the calling agent |

---

## 12 Operability

### 12.1 Deployment unit

Part of the `ova` Python package; no independent deployment artifact. Imported as
`ova.rubric`.

### 12.2 Deployment topology

Runs wherever `ova` runs — a developer machine or CI runner. No replicas, no
affinity.

### 12.3 Release strategy

Released with `ova` (the package); dev-only tool, no blue/green / canary. "Roll
back" = check out an earlier `ova` revision.

### 12.4 Runbook

Common failure mode: a README that *was* passing starts failing after a spec
bump → run `ova check --rubric`, read the `code` + `fix` on each finding, edit the
README's §3.0 block or answer matrix accordingly. A `schema_version_outdated`
warning means: renumber rows to v1.3 + set `> Schema: question-set-v1.3`. No
external runbook link — the findings carry their own fix hints.

### 12.5 Upgrade flow

Spec bump (v1.3 → v1.4): edit the catalogs (`BASELINE`, `OVERLAY_QUESTIONS`,
`ENUMS`, `REQUIRED_DECL_FIELDS_V13`) + raise the version gate in `grade_module`,
then update `test_rubric.py`. Existing v1.3 READMEs keep passing version-agnostic
checks and earn a `schema_version_outdated` nudge until upgraded — no forced
flag-day.

---

## 13 Build, test, deploy & compatibility

### 13.1 Build command

No build step (Python). Lint / typecheck via the repo's standard `ova` dev
tooling; import as `from ova import rubric`.

### 13.2 Test matrix

[`ova/tests/test_rubric.py`](../../../ova/tests/test_rubric.py): unit tests for
each parser + one test per rule firing on a crafted defect, plus a
**mutation suite** (`MUTATIONS` / `test_mutation_is_caught`). Each mutation
injects exactly one defect and asserts (a) the conformant fixture does **not**
already raise that code and (b) the mutated doc **does** — the anti-rubber-stamp
guard that proves no rule is dead. CI runs the full pytest module.

### 13.3 Deploy artifact

Python source inside the `ova` package — no binary / blob / signing.
**Two §6.2 rules are deferred** and not built into this artifact yet:

- **Rule 13** (`responsibility_delegation` path existence): needs a `git
  ls-files` check; the §3.0 paths are parsed but their existence is not yet
  validated here.
- **Rule 17** (Q14.4a `proposed_action` column lint): needs a drift-table
  column parser. The example READMEs already carry the column; the lint is not
  yet machine-enforced.

These are tracked in §14 and §15.2.

### 13.4 API version compatibility

The grader's "API" is the §6.2 contract version it accepts. Forward-tolerant of
older `> Schema:` headers (§2.1); v1.3 is the current pin. Adding questions is
backward-compatible for the grader (older docs down-tier); removing a baseline
question would be the breaking direction.

### 13.5 Cross-platform portability

Pure Python (regex + `pathlib` + `ruamel.yaml`); runs on any platform `ova`
runs on (Linux / macOS / Windows). No platform-specific code.

### 13.6a Schema / wire migration — downstream pin

`rubric` pins the question-set spec at v1.3. When the spec advances, the
migration is the catalog edit in §12.5; there is no external migration tool to
run — the grader *is* the consumer, and it down-tiers older docs automatically.

### 13.6b Schema / wire migration — self-owned

`rubric` owns no wire that downstream consumers pin. Its only output is the
`Finding` list, whose shape is owned by [`commands/check`](../README.md)
(§1). No self-owned schema to version.

---

## 14 Evolution & roadmap

### 14.1 MVP stage

Current M1: 16 of the 18 §6.2 rules implemented + mutation-tested (coverage,
token validity, anchor resolution, fold-consistency 11b/12/14/15, freshness 16,
subsection 18, schema-version-awareness, legacy 4-tile detection). Rules 13 + 17
deferred (§13.3).

### 14.2 Short / medium / long term

- Short: land rules 13 (delegation path existence via `git ls-files`) + 17
  (Q14.4a column lint).
- Medium: O-cost-bearing overlay coverage (currently warn-only due to the `OC`
  prefix collision, §3).
- Long: a `--fix`-style suggestion mode that drafts the missing matrix rows.

### 14.3 Known tech debt / sunset

- The `OC` prefix is shared by O-core and O-cost-bearing in the spec — keyed by
  overlay name as a workaround; cost-bearing coverage left soft.
- Anchor resolution uses a lax CJK-containment fallback (`_anchor_resolves`) that
  can over-accept; tightening it risks false negatives, so it is intentionally
  lenient. No sunset planned — this module is the active enforcement path.

---

## 15 Risks & open issues

### 15.1 Known risks

| risk | impact | mitigation | owner | due |
|---|---|---|---|---|
| Deferred rules 13/17 let a doc pass that the full §6.2 would flag | partial enforcement gap | example READMEs hand-carry the missing fields; land the rules | ova maintainers | M1.5 |
| Lax anchor fallback over-accepts a wrong anchor | a ✅ row points at a non-section but passes | tighten `_anchor_resolves` once a real false-pass is observed | ova maintainers | when observed |
| Spec drift: a v1.4 doc graded against v1.3 silently | newer questions unchecked | bump catalogs + version gate per §12.5 | ova maintainers | next spec bump |

### 15.2 Open issues

- Rule 13 needs a git boundary — should path-existence run via `git ls-files`
  (clean tree only) or filesystem `exists()` (works in dirty trees but accepts
  untracked files)? Blocks landing rule 13.
- Rule 17 needs a markdown-table column parser shared with a future Q14.4a
  drift checker; decide whether that parser lives here or in a shared util.

---

## 16 Glossary

| term | definition |
|---|---|
| **declaration block** | the fenced `yaml` §3.0 block carrying `module_layer:` etc.; parsed by `extract_declaration` |
| **answer matrix** | the terminal `## Answer matrix` table mapping every question to an answer token |
| **fold** | a §3.0 declaration (e.g. `audit_posture: none`) that collapses a question to `✅ (folded)` / `N/A`; consistency checked by rules 11b/12/14/15 |
| **substantive answer** | a bare `✅` (`kind == "ok"`); the only answer that trips a fold rule (§2.3) |
| **baseline** | the universal G1-G16 question set every v1.3 README must cover (`BASELINE` dict) |
| **overlay** | extra questions triggered by layer (`O-core/domain/service`) or type (`L-public-api` …) |
| **schema-awareness** | down-tiering grading to version-agnostic checks when `> Schema:` is older than v1.3 (§2.1) |
| **legacy 4-tile** | the deprecated module shape (`intent/structure/semantics/physical.md`); detected, not graded |
| **mutation suite** | the anti-rubber-stamp test that proves each rule fires on a defect and not on the fixture |

---

## Answer matrix

> Schema: question-set-v1.3
> Module type: tooling
> Overlays applied: (none — module_layer=tooling)
> SLO maturity: L0
> trust_class: internal-trusted
> external_clients: 0
> audit_posture: none

### Baseline G1-G8

| Q | answer | anchor | rationale |
|---|---|---|---|
| Q1.1 | ✅ | §0 | — |
| Q1.2 | ✅ | §1 | — |
| Q1.3 | ✅ (folded) | — | internal infra; owner = ova maintainers, see [`../README.md`](../README.md) |
| Q1.4 | ✅ | §6.5 | — |
| Q1.5 | ✅ | §4.2 | — |
| Q1.6 | ✅ (folded) | — | repo-level OWNERS / governance.md |
| Q2.1 | ✅ | §4.2 | — |
| Q2.2 | ✅ (folded) | — | repo-level coding_standards / governance |
| Q2.3 | N/A | — | no regulatory surface; local dev lint |
| Q2.4 | N/A | — | internal tooling; resource decisions are repo-level |
| Q3.1 | ✅ | §3 | — |
| Q3.2 | ✅ | §3 | — |
| Q3.3 | ✅ | §3 | — |
| Q3.4 | ✅ | §3 | — |
| Q4.1 | ✅ | §4.1 | — |
| Q4.2 | ✅ | §4.2 | — |
| Q4.3 | ✅ | §4.3 | — |
| Q4.4 | ✅ | §4.4 | — |
| Q5.1 | ✅ | §5.1 | — |
| Q5.2 | ✅ | §5.2 | — |
| Q5.3 | ✅ | §5.3 | — |
| Q5.4 | ✅ | §5.4 | — |
| Q5.4b | N/A | — | module_layer=tooling; only services/domains answer the transport-scheduler sub-axis |
| Q5.5 | ✅ | §5.5 | — |
| Q5.6 | ✅ | §5.6 | — |
| Q6.1 | ✅ | §6.1 | — |
| Q6.2 | ✅ | §6.2 | — |
| Q6.3 | ✅ | §6.3 | — |
| Q6.4 | ✅ | §6.4 | — |
| Q6.5 | ✅ | §6.5 | — |
| Q7.1 | ✅ | §7.1 | — |
| Q7.2 | ✅ | §7.2 | — |
| Q7.3 | ✅ | §7.3 | — |
| Q7.4 | ✅ | §7.4 | — |
| Q7.5 | ✅ | §7.5 | — |
| Q8.1 | ✅ | §8.1 | — |
| Q8.2 | ✅ | §8.2 | — |
| Q8.3 | N/A | — | slo_maturity=L0 |
| Q8.4 | N/A | — | slo_maturity=L0 |
| Q8.5 | N/A | — | slo_maturity=L0 |
| Q8.6 | ✅ | §8.6 | — |
| Q8.7 | ✅ | §8.7 | — |
| Q8.8 | ✅ | §8.8 | — |
| Q8.9 | ✅ | §8.9 | — |

### Baseline G9-G16

| Q | answer | anchor | rationale |
|---|---|---|---|
| Q9.1 | ✅ | §9.1 | — |
| Q9.2 | N/A | — | no process; CLI is re-invoked on demand, see §9.2 |
| Q9.3 | ✅ | §9.3 | — |
| Q9.4 | ✅ | §9.4 | — |
| Q9.5 | N/A | — | no load / concurrency surface, see §9.5 |
| Q9.6 | N/A | — | stateless local tool; no cross-region DR |
| Q10.1a | ✅ | §10.1 | — |
| Q10.1b | N/A | — | not firmware/OTA/plugin-loadable; ships in the ova package |
| Q10.2 | ✅ | §10.2 | — |
| Q10.3 | ✅ (folded) | — | audit_posture=none |
| Q10.4 | ✅ (folded) | — | threat-model delegated to governance.md |
| Q11.1 | ✅ | §11.1 | — |
| Q11.2 | ✅ | §11.2 | — |
| Q11.3 | ✅ | §11.3 | — |
| Q12.1 | ✅ | §12.1 | — |
| Q12.2 | ✅ | §12.2 | — |
| Q12.3 | ✅ | §12.3 | — |
| Q12.4 | ✅ | §12.4 | — |
| Q12.5 | ✅ | §12.5 | — |
| Q13.1 | ✅ | §13.1 | — |
| Q13.2 | ✅ | §13.2 | — |
| Q13.3 | ✅ | §13.3 | — |
| Q13.4 | ✅ | §13.4 | — |
| Q13.5 | ✅ | §13.5 | — |
| Q13.6a | ✅ | §13.6a | — |
| Q13.6b | ✅ | §13.6b | — |
| Q14.1 | ✅ | §14.1 | — |
| Q14.2 | ✅ | §14.2 | — |
| Q14.3 | ✅ | §14.3 | — |
| Q14.4a | ⚠️ TODO-accepted | — | rule 17 (Q14.4a column lint) deferred; doc carries no live drift, revisit when rule 17 lands |
| Q14.4b | ✅ | §14.2 | — |
| Q15.1 | ✅ | §15.1 | — |
| Q15.2 | ✅ | §15.2 | — |
| Q16.1 | ✅ | §16 | — |
