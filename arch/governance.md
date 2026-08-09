# Governance

Default rules every module inherits. Override only when a module has
its own owner or review pipeline (none currently override).

## Ownership

The repo has a single maintainer line during the milestone-0 rebuild.
There are no per-module owners yet; everything routes through the
maintainer for now.

When module-level ownership is introduced (post-Phase 5), each module
will declare an `owner` field in its `physical.md` and the override
will live in a local `governance.md`.

## Review process

Every change lands through a pull request — even from the maintainer.

PRs must:

1. Use the template at `.github/pull_request_template.md`.
2. List the affected `arch/` modules in the template's
   "Affected modules" section.
3. Pass the public-surface policy and `ova check` locally and in CI
   (`.github/workflows/ci.yml`: public-surface policy + ruff check +
   ruff format check + pytest + `ova check --arch-root ../arch` +
   `ova check --rubric --arch-root ../arch` + compile + build).
4. Include test changes when behavior changes.

Reviewers MUST verify:

- The module md actually reflects what changed in code (intent /
  semantics drift is the most common failure mode).
- No hand-edits to `index.yaml` / `todo.yaml` / `roadmap.yaml`.
- Cross-references resolve (the hook catches this when it runs;
  reviewers double-check on tricky moves).
- Public examples are synthetic and the public-surface policy passes;
  real private identifiers are never allowlisted into the public tree.

Self-review is allowed for trivial changes (typos, doc-only fixes
under `arch/`); anything touching code or yaml needs a second pair of
eyes when one is available.

## Decision records

Architecturally significant decisions are recorded in:

1. The relevant module's `evolution.md` (when the decision is
   module-local).
2. The repo-level [evolution.md](evolution.md) when it affects
   everyone.
3. A milestone planning doc (`arch/milestoneN.md`) when the decision
   is part of a phased plan.

We do not maintain a separate ADR directory — the seven-section model
absorbs that role.

## Disagreements

When two contributors disagree on intent or structure:

1. Both sides write their position into the affected module's md (use
   a clearly-marked "Open question" subsection).
2. The maintainer makes a call, edits the md to remove the open
   question, and links the PR or issue where the decision happened.
3. The losing side's reasoning is preserved in `evolution.md` so
   future readers see why we didn't take that path.

## Audit cadence

`ova audit` is run:

- Locally before every PR that touches a foundation file
  (`tech_stack.md`, `coding_standards.md`, repo-level
  `evolution.md` / `governance.md`).
- Periodically (target: weekly during active development) by the
  maintainer to catch drift in long-tail modules.

A high-confidence drift signal that goes uncleared for two weeks is a
governance failure — fix the process, not just the symptom.

## What we don't do

- Voting / quorum.
- Mandatory two-reviewer minimum (we don't have enough eyes pre-1.0).
- Auto-merge after CI green; humans land every change.
