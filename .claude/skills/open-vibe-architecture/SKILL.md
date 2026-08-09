---
name: open-vibe-architecture
description: |
  Use when working in a repo that uses ova (open-vibe-architecture) for
  architecture-as-md, OR when asked to bootstrap arch/ + ova in a repo
  that doesn't have one yet. Triggers on: editing files under arch/,
  adding or modifying modules, changing tech_stack.md /
  coding_standards.md / repo-level evolution.md / governance.md, running
  ova commands, any task asking to set up architecture-as-md / arch/ /
  ova in a fresh repo, or any task that needs to reconcile code changes
  with the arch/ system of record.
---

# open-vibe-architecture

This repo uses `arch/` (markdown system of record) + `ova` (Python CLI) to
keep architecture and code in sync. You are the agent that operates both;
humans only read `arch/**.md` and `ova` output.

## Hard rules

- `arch/<module>/README.md`: you write narrative — single doc per module
  with §3.0 declaration block + body sections + answer matrix.
- `arch/*.yaml` (`index.yaml`, `todo.yaml`, `roadmap.yaml`): only `ova` writes; never hand-edit.
- Before touching code, read the owning module's `README.md`.
- After touching code, decide if the README needs writing back; if yes, do it.
- Run `ova check` after any non-trivial arch or code change.
- Cross-references between modules use markdown relative links
  (e.g. `[errors](../errors/README.md)`); never invent custom syntax.
- Anchor slugs derive from headings by lowercasing and replacing
  non-word chars (including `/`, `(`, `)`, `:`) with `-`, so
  `## CI / local validation` becomes `#ci---local-validation` with
  multiple dashes. **Prefer plain-word headings** (avoid `/`, `:`,
  `(`, `)` in headings you'll link to) to sidestep slug confusion
  entirely. Anchor matching for the answer matrix accepts both
  GitHub-style slugs and `§N.M` symbolic refs (CJK headings are
  flaky on raw slugs). If `ova check` reports `broken_anchor`,
  rename the heading rather than hand-rolling an anchor.
- External relative links from `arch/` to other tracked files in
  the same repo (e.g. `../docs/cpp_architecture.md`) are
  acceptable; `ova check` surfaces them as warnings, not errors.
  Don't duplicate sibling docs into `arch/` to silence the warning
  — link.
- Renames or moves use `ova refactor mv`, not manual fs operations.

## Doc shape: single README + answer matrix

**Each module has one `README.md`.** Write it as continuous narrative
organized by the module's logical flow — not by question category. A
typical arc:

```
§0 一句话定位 → §1 设计公理 → §2 决策归属 → §3 内部结构 →
§4 运行时拓扑 → §5 通信表面 → §6 状态 + 持久化 → §7 SLO + 性能 →
§8 失败 + 弹性 → §9 安全 → §10 配置 + 可观测 → §11 部署 + 升级 →
§12 演进 + roadmap → §13 doc-vs-code drift → §14 风险 + 开放问题 →
§15 术语 → ## Answer matrix
```

Adjust order to fit the module — what matters is that the doc reads
top-to-bottom as a single argument, and that the answer matrix at the
end maps every required question (`arch/question-set-v1.3.md` §3) to
either a body anchor (✅), a TODO subtype, an N/A with rationale, or a
folded answer.

**When to split into multiple files (rare, opt-in):**

- Truly separable specs that warrant their own ~1000-line contract doc:
  `<module>/specs/<spec-name>.md` (the README still references them).
- Nested submodules with their own evolution lifecycle, owners, or PR
  scope: `<module>/<sub>/README.md` (the parent README orchestrates).

**Never split** the README into the legacy 4-tile (intent / structure /
semantics / physical). That layout is deprecated; if encountered,
migrate to single README + matrix during the next module touch.

## Module declaration block (§3.0, mandatory at top of every README)

Every module README begins with a YAML codeblock that drives `ova
check` lint folding:

```yaml
---
trust_class: internal-trusted   # public-facing | internal-trusted | internal-restricted
module_layer: services          # core | domains | services | firmware | infra | tooling
module_type:                    # multi-select; drives type overlays
  - data-store                  # also: public-api | ui-surface | edge-firmware | volatile-state | cost-bearing
overlays_applied:               # which overlay question subsets this README answers
  - O-service                   # auto-derived from module_layer
  - L-data-store                # auto-derived from module_type
responsibility_delegation:      # foreign concerns delegated to other modules — fan-out OK
  wire-schema-parameter: example-platform/runtime/parameter
  restart-policy: ops/oci-runtime-image
slo_maturity: L0                # L0 | L0-with-soft-notes | L1 | L2 | L3
hardrt_maturity: N/A            # N/A | HardRT-N0 | HardRT-N1 | HardRT-N2 | HardRT-N3 (firmware / hard-RT only)
audit_posture: none             # none | event-log | structured-audit | external-siem
external_clients: 0             # int; 0 = monorepo-internal-only (folds L-public-api LA.*)
arch_md_last_verified: 2026-05-09  # YYYY-MM-DD; > 90 days ⇒ Q14.4 lint warn
---
```

Lint folds many answers from this block (e.g. `trust_class:
internal-trusted` ⇒ Q10.1 = `✅ folded`; `slo_maturity: L0` ⇒
Q8.3-Q8.5 = `N/A folded`). Full schema and fold rules in
`arch/question-set-v1.3.md` §3.0 + §6.2.

## Question set v1.3

The full rubric is at `arch/question-set-v1.3.md`. The skill teaches
*when* to consult it; the rubric defines *what* needs answering.
Universal baseline = G1-G16 (Identity / Constraints / Decisions /
Structure / Runtime / Communication / State / Quality+SLO / Failure /
Security / Config+Observability / Operability / Build+Test+Compat /
Evolution / Risks / Glossary).

Layer overlay = O-core / O-domain / O-service (auto-derived from
`module_layer:`). Type overlays = L-public-api / L-data-store /
L-ui-surface / L-edge / L-firmware / O-cost-bearing (opt-in via
`module_type:`).

Typical README: 50-70 matrix rows + 800-1200 lines of body. Fat
modules with 3+ overlays: ~85 rows + 1000-1500 lines. Above 40 rows the
matrix MUST be subsectioned by G category (`### Baseline G1-G8` etc.)
— `ova check` warns otherwise.

## Density signal

If the README has no numbered design axioms, no topology diagram in
the structure section, no interface tables in the communication
section, or no SLI/SLO declarations in the SLO section — the module
is under-described. Aspirational prose without artifacts ("X owns Y",
"X is responsible for Z") is the canonical under-investment.

The answer matrix is the strict completeness gate (every required
question must have a row); body density is the soft quality gate (a
matrix row pointing to a one-line section is a code smell). Hand-
written architecture docs by experienced engineers consistently land
600-1300 lines of body across the sections that the question set
asks about.

## Decision tree

### A. Adding a new module

0. **Survey prior art before deciding the design.** If this module embodies
   a non-trivial design decision with ≥2 credible approaches (a build-vs-reuse
   call, a choice of library/protocol/pattern), run the **`design-survey`**
   skill FIRST: it produces a prior-art comparison (classic patterns / OSS
   implementations / reusable libraries) as a markdown table + HTML decision
   page, and gates on a human picking. Then write §3.0 to reflect the chosen
   approach and cite the survey from Q3.1 (decisions / rejected alternatives)
   and Q3.3 (design-doc links). Skip this only for modules with one obvious
   shape or that merely document already-built code.
1. Decide path: `arch/<parent>/<new>/README.md` (single file).
2. Author the §3.0 declaration block at the top — drives lint fold
   coverage from the start.
3. Write narrative body sections in module-logical order. Multiple
   questions can be answered in one section; don't structure body by
   question category.
4. Append `## Answer matrix` covering G1-G16 + every overlay implied
   by `module_layer:` + every overlay listed in `module_type:` +
   `overlays_applied:`. Group by G when > 40 rows.
5. Apply the split heuristic only when warranted: separable specs →
   `specs/<spec>.md`; nested submodule with own lifecycle →
   `<sub>/README.md`. Default is single file. **Don't** create the
   legacy 4-tile.
6. Cross-references to other modules via markdown relative links
   (`../<other-module>/README.md`).
7. `ova sync` so index.yaml registers the new module.
8. `ova set <module> --completion planned --summary "<one line>"`.
9. If concrete work items exist: `ova todo add <module> "<title>"`.

### B. Modifying an existing module

1. Read the module's `README.md` first — both the §3.0 declaration
   block and the relevant body section(s) for what you're changing.
2. If the change breaks intent / axioms / contracts → update the
   relevant body section + answer matrix BEFORE writing code.
3. If the change is implementation-only → write code, then update
   relevant sections (typically §3 internal structure, §4 runtime, §10
   config/observability, §11 deploy) + adjust matrix anchors.
4. If the change adds doc-vs-code drift to the README, update §13
   drift table OR resolve the drift before merging.
5. If completion advanced (e.g. partial → implemented):
   `ova set <path> --completion <new> --updated today`.
6. Bump `arch_md_last_verified:` in §3.0 to today's date when you've
   reverified relevant sections against current code.
7. If a tracked todo is closed by this change:
   `ova todo done <id>` or `ova todo link-mr <id> <mr-url>`.

### C. Foundation file changed (tech_stack / coding_standards / repo-level evolution / governance)

1. `ova audit` returns affected modules with confidence:
   - `high`: module explicitly references the changed file
   - `low`: module only inherits implicitly
2. For each `high`: read the diff + the module's README, judge
   semantic impact, update README (typically §G2 Constraints, §G14
   Compatibility) and `ova set --updated today` if affected.
3. For each `low`: usually `ova ack <module> --foundation <name>` after a
   quick read; if real impact found, treat as `high`.
4. Never silently bump foundation_seen hashes without reading.

### D. Starting a new PR

1. `ova board --by milestone` (or `ova todo list` / `ova roadmap
   list` for narrower views) — see current backlog grouped by
   milestone → feature → todo.
2. Pick a todo. **Read `arch/todos/<id>.md` in full** — title is in
   yaml for ergonomics but acceptance + notes are in the md. Yaml
   only carries id / path / status / dates / linked_mr.
3. If the todo isn't linked to a feature yet but should be:
   `ova todo set-feature <id> F-NNN` (or `--clear` to remove a
   stale link). New todos take `--feature F-NNN` at `add` time;
   `set-feature` is for retro-linking.
4. Identify the modules the todo touches; follow A / B / C above.
5. While working, edit `arch/todos/<id>.md` to:
   - keep the `## Acceptance` checklist current (tick boxes as you
     verify each criterion)
   - append `## Notes` with decisions, gotchas, surprises
6. When the todo's acceptance is met:
   - `ova todo done <id>` (status flip)
   - `ova todo link-mr <id> <pr-url>` once the PR is open
7. Fill the PR template: affected modules, todo id, md-updated y/n.

### Adding a new todo

`ova todo add <module> "<title>" [--feature F-NNN] [--type
feature|fix|refactor|chore|docs]` creates the entry in
`arch/todo.yaml` AND a skeleton `arch/todos/t-NNN.md` with
frontmatter + H1 + empty `## Acceptance` and `## Notes` sections.

Immediately after `ova todo add`, edit the new md file to fill in
acceptance criteria. A todo without acceptance criteria is a TBD,
not a todo — it should be `## Notes` only or rejected.

If you forgot to pass `--feature F-NNN` at create time, retro-link
with `ova todo set-feature <id> F-NNN`; clear a stale link with
`ova todo set-feature <id> --clear`.

### F. Working a feature lifecycle

A **feature** is a work unit larger than a single todo and smaller
than a milestone. It owns a description, an acceptance checklist,
and an append-only execution log. State lives split between
`arch/features.yaml` (ova-managed) and `arch/features/F-NNN.md`
(agent-written).

When a feature introduces a non-trivial design decision (a new approach,
a build-vs-reuse call), run the **`design-survey`** skill before locking the
approach and reference the resulting survey in the feature's `## Description`
/ execution log — same prior-art gate as branch A step 0.

1. **Create.** `ova feature add "<title>" --module <id> [--module
   <id> ...] [--tag <name> ...] [--description <text>] [--milestone
   m-NNN]` writes both yaml entry and md skeleton. The optional
   `--milestone` is sugar that also attaches the feature to that
   milestone in one call. Edit the md immediately to write
   `## Description` and seed `## Acceptance` bullets. **The skeleton
   contains a `(TODO: define what done looks like; …)` placeholder
   bullet — replace it, don't append to it.** ova counts every
   `[ ]`/`[x]` line, so leaving the placeholder gives you a noisy
   `0/1 unverified` from day one. A feature without acceptance
   criteria is a TBD, not a feature — keep it as `## Description`
   only or reject it; don't ship a 0-bullet feature into the index.
2. **Attach to a milestone (if not already).** `ova roadmap attach
   <milestone_id> <feature_id> [<feature_id>...]` records the
   milestone↔feature linkage in `roadmap.yaml`. The relationship
   is **single-direction** (milestone holds the feature list;
   feature md has no `milestone:` field), so attach / detach is
   the only way to change it. Frozen milestones (status=done /
   cancelled) refuse attach/detach with `milestone_frozen`. It is
   also valid for a feature to live without a milestone — ongoing
   maintenance / tooling lifecycles often shouldn't be in any
   roadmap bucket.
3. **Decompose into todos.** For each meaningful unit of work
   under the feature, `ova todo add <module> "<title>" --feature
   F-NNN` so the todo's frontmatter binds to it. `ova check` will
   error on todos pointing at non-existent features. Use
   `ova todo set-feature <t> F-NNN` to retro-link an existing
   todo.
4. **Tick acceptance live.** As each acceptance criterion is met,
   flip `[ ]` → `[x]` in the feature md. ova derives status from
   the tick count; you don't set status manually.
5. **Append to `## Execution log`.** Every meaningful step gets a
   dated entry: `### YYYY-MM-DD — short note`. Mention the PRs,
   decisions, surprises. The log doubles as PR description
   material when the feature ships.
6. **Acceptance is whatever you decide — but prefer evidence-bound
   bullets.** Unit test, integration, joint-debug, benchmark, "ran
   in prod a week without crashing" — any text is fine; ova doesn't
   run anything, it just counts ticks. Bullets that name a commit
   hash, a Bazel test target, a CI job, or a specific PR / MR id
   age much better than wish-list prose ("works correctly", "tested
   thoroughly") — concrete pointers stay verifiable months later.
7. **Inspect with `ova roadmap show <m-id>`** to see all features
   attached to a milestone with their current status. Use
   `ova board --by milestone` to see the full milestone → feature
   → todo tree at any time.

When all acceptance is `[x]`, the feature is `verified`. Mark any
todos closed via `ova todo done`; the milestone the feature
contributes to advances when its other features land too. If a
feature shipped wrong-milestone, detach with `ova roadmap detach
<m-id> <f-id>` (loud — errors if it wasn't attached) and re-attach
to the right one.

### E. Bootstrapping arch/ in a repo that doesn't have one yet

You have been dropped into a repository that has working code but no
`arch/`. The runtime gives you small signals (`ova check` lists what's
missing); the methodology is yours.

1. **Read identity signals BEFORE creating anything.** Spend the first
   pass reading, not writing:
   - `README.md` (and any `README.<lang>.md`) — what is this project?
   - language manifest: `pyproject.toml` / `package.json` / `Cargo.toml`
     / `go.mod` / `Gemfile` / etc. — language, runtime version, deps
   - `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` if present
   - `.github/workflows/` — what CI exists
   - `ls` of repo root and the obvious source directory (`src/` /
     `app/` / `pkg/` / `cmd/`) to see source-tree shape
   - `git log --oneline -20` for activity hot-spots
2. **Bootstrap arch/ skeleton via the runtime.** `mkdir arch && ova
   check` — `ova check` returns the 5 missing root files
   (`overview.md`, `tech_stack.md`, `coding_standards.md`,
   `evolution.md`, `governance.md`) with fix hints. That is your
   initial to-do list.
3. **Write the 5 root foundation md files** based on what you read in
   step 1. The ova reference repo's own `arch/<file>.md` is a working
   template — adapt content, keep section structure. Don't invent prose
   that isn't grounded in what step 1 told you.
4. **Classify top-level dirs BEFORE picking modules.** This is the
   single highest-stakes call in bootstrap. Each top-level
   directory is one of:
   - **capability dir** — a vertical concern with its own
     intent / acceptance (`auth/`, `billing/`, `perception/`,
     `mapping/`, `supervisor/`). **Each capability becomes one
     module.**
   - **layer / aspect dir** — a horizontal slice across many
     capabilities (`core/`, `domains/`, `services/`, `lib/`,
     `app/`, `pkg/`, `cmd/`, `internal/`). **DO NOT register
     these as modules.** Identify the capabilities that span
     them, register the capabilities; layer-level invariants
     ("every domain talks to services through interfaces in
     core/") go into `arch/coding_standards.md` as repo-wide
     rules.
   - **mixed repo** (some capability dirs, some layer dirs) —
     apply the two rules above per dir. Common in monorepos that
     grew from a single product into a platform.

   The default rule "one module per top-level src directory"
   only works when the repo is already capability-organized.
   For layered repos it splinters every cross-cutting
   capability across N modules and destroys ova's leverage —
   work on one capability now means reading + updating N
   modules, with no single home for that capability's intent.

   **Smell test:** if a single PR-scoped change ("fix a
   perception bug") would require reading ≥2 module READMEs, the
   decomposition is wrong. Modules should match the unit of PR
   scope. "Layer parent module + per-product child module" (a
   nested layer×product tree) fails this test on layered repos
   — it just relocates the cross-cutting from "1 huge module"
   to "N tiny modules touched by every product change."

**4.5. Pause and align with user before §E.5 discovery.** §E.4
   classification is the single highest-stakes call in bootstrap. Show
   the user the proposed module list + a one-line rationale per module
   (capability vs layer, why this grouping). Wait for explicit
   confirmation before running §E.5. **Auto mode does NOT bypass this
   gate** — bootstrap is an alignment-heavy workflow, not autonomous
   execution. Running §E.5's exhaustive discovery + skeleton READMEs on
   an unconfirmed decomposition burns context on the wrong shape and
   creates work that needs to be unwound. The single sentence you most
   want to hear from the user before proceeding is "yes, that list is
   right" — if you don't have it, you don't start §E.5.

5. **Discovery must be exhaustive.** If you see ~14 capabilities
   under the source tree, register all 14 as modules with
   shallow content (single README skeleton per module —
   §3.0 declaration block + section placeholders + empty answer
   matrix; completion=`partial` or `diverged`). Do **not** stop
   after the first 4-6; missing a capability now means it has no
   arch home until someone notices, which is much later than
   now. Per-section *content density* is a separate axis — see
   the "Density signal" section above for the artifact menu each
   section should contain.

6. **Don't pre-decompose deeply, and apply the merge signal.**
   - **Don't pre-decompose within a capability** on day one — no
     `perception/inference/`, `perception/preprocessing/`,
     `perception/postprocessing/` sub-modules until the parent
     README's structure section actually lists 5+ subcomponents
     with distinct evolution. Recurse later via branch A's
     recursive-split heuristic. Per-section *content density* is
     a separate axis from decomposition — thin sections usually
     mean missing artifacts (see "Density signal" above), not
     virtuous brevity.
   - **Merge signal.** If two candidate modules would share
     their completion state, governance, evolution, and PR
     scope (e.g. five hardware-glue daemons under `native/`
     that all retire together, or several legacy sub-areas on
     the same retirement runway), they are one module. Collapse
     them; promote individuals later only when one develops
     independent evolution.

   Each module gets `arch/<module>/README.md` with the §3.0
   declaration block + body sections + answer matrix.
7. **Register and stamp state via the CLI** (after E.6's module
   dirs exist on disk; `ova sync` has nothing to register
   otherwise):
   - `ova sync` — registers modules, captures foundation hashes.
   - `ova set <module> --completion <state> --summary "<one-line>" --updated today`
     for each module. Initial completion is usually `partial` (code
     exists, README just written) or `diverged` (code exists, README
     describes intent that doesn't match yet). `planned` is for
     modules that are README-only. `deprecated` is for legacy trees on
     a deprecation runway (maintenance-only, with replacement in
     flight elsewhere in the repo).
   - `ova set` is idempotent and silently skips fields whose value
     hasn't changed. If the printed diff omits a field you just
     set, that just means it already matched — not a bug.
8. **Confirm clean.** `ova check` should exit 0. The first `ova
   sync` will print "foundation_hashes_changed: N" with
   `(new) → <hash>` lines — that is captured-on-arrival, **not**
   drift, so do **not** call `ova ack` to "reconcile" it.
   Subsequent syncs without README edits should be silent.
   Real drift looks like `<old-hash> → <new-hash>` with both
   sides hex.
9. From here, ongoing work follows branches A / B / C / D / F.

### G. Doctrine bump on an existing arch/

You are working in a repo that ALREADY has an `arch/`, but it predates
v1.3 (or predates the §3.0 declaration block / single-doc layout /
answer matrix). §E (Bootstrapping) doesn't apply — there is an arch —
but neither do branches A or B, since you're updating arch *shape*, not
arch *content*. Skip §G only if both old and new shape are already v1.3
single-doc; otherwise use this branch.

Common shapes you'll inherit:

- **Pre-v1.3 four-tile** (`intent.md` / `structure.md` / `semantics.md`
  / `physical.md` per module). Whole tree is in the wrong shape.
- **Thematic-only** (top-level design docs like
  `realtime-X-v1.md` with no per-module READMEs at all). Module
  decomposition has never been done.
- **Partial** (some modules in v1.3, most not). You're mid-migration.

1. **Survey what's there before touching anything.** Read
   `arch/README.md`, top-level thematic docs, all module dirs that
   exist. Tag each existing doc with its shape (v1.3-ready / pre-v1.3
   tile / thematic-only / unclassified).

2. **Run §E.4 classification AGAIN.** Existing per-folder mapping
   ("svc_X module per services/X dir") is often legacy from when the
   repo was simpler; capabilities may have grown across folders since.
   Apply the §E.4 smell test — if a single PR-scoped change would
   require reading ≥2 module READMEs, decomposition is wrong.

3. **PAUSE AND ALIGN with user before writing any v1.3 README.** This
   is the gate (same shape as §E.4.5). Show the user:
   - Proposed module list + per-module capability scope
   - Deltas from current arch/ layout
   - Which existing thematic docs get absorbed / linked / relabeled
     legacy (all three are valid fates — pick up front, not ad-hoc)
   - Wait for explicit confirmation. **Auto mode does NOT bypass.**

4. **For each confirmed module, run §3.0 alignment in PLAIN LANGUAGE.**
   Do NOT ask the user "what's your module_type" — they haven't signed
   up to learn v1.3 taxonomy. Translate plain answers yourself:
   - "What does this module do?" → identity / NOT-do
   - "Who calls into it?" → `external_clients` + `module_type:
     public-api` (if has wire)
   - "Does it own state across calls (session / FSM / per-request)?" →
     `module_type: state-engine`
   - "Does it talk to a database, or have pluggable backend
     implementations?" → `module_type: data-store`
   - "Does it cost real money to run (LLM tokens / cloud bills /
     LiveKit / S3)?" → `module_type: cost-bearing`
   - "Could a public-internet client reach it?" → `trust_class:
     public-internet`; if internal-only → `internal-trusted`
   - "What target latency / availability did anyone write down
     anywhere?" → `slo_maturity: L0-with-soft-notes` if there's an
     aspirational target in any doc; `L0` if nothing at all
   - "If this fails, what wakes up?" → `audit_posture`

   Forcing users to learn the rubric to answer architectural questions
   inverts who's supposed to do the work.

5. **Write README bodies only AFTER §3.0 is confirmed.** §3.0 is the
   contract; body is its explanation. Writing body first invites you to
   re-derive contract from prose, which is brittle. If §3.0 changes
   after body is written, large sections need rewrite — pay that cost
   up front, not at land time.

6. **Existing thematic docs have three valid fates** (decide up front,
   §G.3):
   - **Absorbed:** content folds into a module README; original deleted
     via `ova refactor mv`
   - **Linked:** stays as protocol/design deep-dive; module README
     cross-links from §0 / §2 / §3
   - **Relabeled legacy:** move under `arch/legacy/` if pre-v1.3 design
     that's been superseded but worth keeping for history

7. **Same as §E.7-8 for state registration.** `ova set <module>
   --completion <state>` for each module after disk content lands.
   `partial` is the usual initial completion during a doctrine bump
   (code exists, README freshly written but not yet code-reviewed for
   accuracy).

## Never do

- Hand-edit `arch/index.yaml` / `arch/todo.yaml` / `arch/roadmap.yaml`.
- Write status/score/completion as prose inside module README.
- Skip the module README and edit code directly.
- Create placeholder modules with no `README.md` (or with a README
  missing the §3.0 declaration block — lint will fail).
- Create the legacy 4-tile (`intent.md` / `structure.md` / `physical.md`
  / `semantics.md`) — single README only.
- Invent cross-reference syntax other than markdown relative links.
- Rename or move a module with raw `git mv` / `mv`; use `ova refactor mv`.
- **(Bootstrap / doctrine bump only)** Run a code-survey scoped to a
  single folder before user confirms that folder is a module boundary.
  Surveys narrow your mental model to that folder's facts — running
  the survey is itself a soft decomposition commitment.
- **(Bootstrap / doctrine bump only)** Write README body before §3.0
  declaration block is confirmed by user. §3.0 is the contract; body
  is its explanation; you cannot write the second without the first.
- **(Bootstrap / doctrine bump only)** Ask the user to answer in rubric
  vocabulary (`module_type`, `trust_class`, `slo_maturity`, overlay
  names). Translate plain-language answers into rubric fields yourself.
  See §Always-do "Q&A uses the user's language" for why.

## Always do first

- Before code change in a module: read its README.
- Before changing a foundation file: `ova audit` to scope impact.
- When unsure of arch state: `ova check` to surface current invariants.
- When picking work: `ova todo list` to see the unified backlog.

## Always do during execution

While a todo / PR / refactor is in flight, persist progress as you go
rather than batching at the end. State files lagging behind reality is
the most common drift signal.

- **Tick acceptance live.** In `arch/todos/<id>.md` flip `[ ]` to `[x]`
  on each criterion the moment it's verifiably met. The pre-commit
  state of the todo md is the audit trail; batched ticking loses signal.
- **Append to `## Notes` decisively.** Surprises, dead ends, library
  picks, gotchas — write a one-liner before you forget. "Tried X,
  broke at Y, switched to Z" is gold for the next contributor.
- **Update module README when intent or contracts move.**
  Implementation-only changes only need §G3 internal structure /
  §G4 runtime / §G10 config sections; semantic drift → branch B's
  "update README BEFORE writing code" rule.
- **Bump `arch_md_last_verified:` in §3.0** when reverifying current
  state. Stale dates trip Q14.4 lint warnings at 90 days.
- **Run `ova check` after non-trivial edits.** Don't accumulate broken
  state. The PostEdit hook does this automatically; running it manually
  between hooked edits catches things the hook missed (e.g. a stale md
  file that no Edit went through).
- **Don't batch state mutations either.** When a todo's acceptance is
  met, `ova todo done <id>` immediately. When the PR opens,
  `ova todo link-mr <id> <pr-url>` immediately. yaml state should always
  reflect the actual world.
- **Bootstrap and doctrine bump are Q&A workflows, not code generation.**
  When you're in branch §E or §G, each module needs at least one round of
  user confirmation on §3.0 fields BEFORE README body is written. Auto
  mode applies to autonomous execution within a known shape — not to
  defining the shape. The cost of confirming the wrong shape later
  (rewriting N module READMEs after the contract changes) is much higher
  than the cost of one round of alignment up front.
- **Q&A uses the user's language, not the rubric's.** `module_type` /
  `trust_class` / `slo_maturity` / overlay names are ova internal
  taxonomy — they're how YOU bookkeep, not how you ask. The user signed
  up to make architectural decisions, not to learn your rubric. Ask in
  plain language ("does this module own session state across calls?",
  "could a public-internet client reach this?") and translate plain
  answers into rubric fields yourself. **Symptom this rule is being
  violated: the user says "I don't know what that means" mid-Q&A**, or
  they pick options that don't match what they later describe in their
  own words. When you see that, stop, restart the question in plain
  language, and write a memory entry on the gap you exposed.
