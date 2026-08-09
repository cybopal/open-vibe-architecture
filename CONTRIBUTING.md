# Contributing

This repository tracks its own architecture under `arch/`. The
`ova` CLI keeps `arch/` and code in sync. Contributions follow the
same workflow as any other repository that adopts this design.

## Setup

```bash
cd ova
uv venv .venv
uv pip install -e .[dev]
.venv/bin/pytest -q
.venv/bin/ova check --arch-root ../arch
.venv/bin/ova check --rubric --arch-root ../arch
.venv/bin/python ../tools/check_public_surface.py
```

Requirements: Python ≥3.12, `uv` (or `pip`).

## Workflow

For every change:

1. **Read the relevant module README before changing code.** Read its
   §3.0 declaration, the sections relevant to the change, and the answer
   matrix. The skill at `.claude/skills/open-vibe-architecture/SKILL.md`
   has the full decision tree.
2. **Make the change.** Keep code and md updates in the same PR
   when intent or contracts move. For implementation-only changes, update
   the README's internal-structure, runtime, configuration, or deployment
   sections when their claims changed.
3. **Run both OVA checks locally.** `ova check` validates files,
   links, anchors, state references, and folder topology;
   `ova check --rubric` validates module declarations and answer-matrix
   coverage. The repo's PostEdit hook
   (`.claude/hooks/arch-check.sh`) runs the same check
   automatically when an agent edits files under `arch/`.
4. **Run the test suite.** `cd ova && .venv/bin/pytest -q` from the
   repo root.
5. **Run lint + format.**
   `cd ova && .venv/bin/ruff check src tests ../tools` and
   `cd ova && .venv/bin/ruff format --check src tests ../tools` should both
   exit clean. `ruff check --fix` is safe to apply; review
   `ruff format` diffs before applying.
6. **Run the public-surface policy.**
   `cd ova && .venv/bin/python ../tools/check_public_surface.py`
   rejects known private organization, repository, ticket, platform,
   personal, and absolute-home-path identifiers. Add synthetic examples
   instead of allowlisting real internal names.
7. **Update state via `ova`, never by hand-editing yaml.** Use
   `ova set` for completion / summary / updated, `ova todo` for
   work items, `ova roadmap` for milestones, `ova ack` to bump
   `foundation_seen` after reviewing a foundation file change.

## Pull requests

The PR template at `.github/pull_request_template.md` asks for:

- Affected `arch/` modules.
- Whether `ova check` passes locally.
- Linked todo / milestone ids if applicable.
- A short summary describing the *why*.

Reviewers verify that the module README actually reflects what changed
in code (intent and contract drift are the most common failure modes)
and that no hand-edits to `arch/index.yaml` / `arch/todo.yaml` /
`arch/roadmap.yaml` slipped through.

Self-review is allowed for typos and doc-only fixes under `arch/`;
anything touching code or yaml needs a second pair of eyes when
one is available.

See [arch/governance.md](arch/governance.md) for the full review
process.

## Foundation file changes

If your PR edits any of these foundation files at `arch/` root:

- `tech_stack.md`
- `coding_standards.md`
- `evolution.md`
- `governance.md`

run `ova audit` afterward. It lists every module whose
`foundation_seen` hash is now stale, with confidence:

- `high` — the module's md explicitly references the changed file.
  Read the diff, decide if the module's intent or semantics moved,
  update the module md if so, then `ova ack <module> --foundation
  <name>`.
- `low` — the module only inherits implicitly. Usually `ova ack`
  after a quick read; treat as `high` if real impact is found.

## Current limits

- Auto-generation of md from code.
- Automatic code-to-document drift detection. `ova audit` currently
  covers foundation-document hashes only.
- Claims that OVA has already improved coding-agent success rate or token
  efficiency; that requires controlled evaluation.
- Mandatory two-reviewer minimum (we don't have enough eyes
  pre-1.0).

## Code of conduct

[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Security issues:
[SECURITY.md](SECURITY.md).
