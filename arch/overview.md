# open-vibe-architecture — Overview

System of record for an experimental architecture-as-md workflow: humans read
`arch/**.md` and `ova` output; agents operate `ova` and write md back when code
changes break declared intent.

## Components

- `arch/<module>/README.md` — one narrative doc per module: a §3.0
  declaration block + body sections + a terminal answer matrix, maintained
  by humans + agents. (The deprecated 4-tile — `intent`/`structure`/
  `semantics`/`physical` — is no longer used; see
  [evolution.md](evolution.md).)
- `arch/*.yaml` (`index.yaml`, `todo.yaml`, `roadmap.yaml`,
  `features.yaml`) — atomic state, written only by `ova`.
- [ova CLI](ova/README.md) — Python tool that reconciles fs ↔ yaml,
  validates topology, mutates state, and grades module READMEs against the
  question-set rubric ([ova/rubric](ova/rubric/README.md)).
- `.claude/skills/open-vibe-architecture/` — skill that teaches agents
  the decision tree (when to read which md, when to call which ova
  command).
- `.claude/hooks/arch-check.sh` — PostEdit hook that runs `ova check`
  on changes touching `arch/`.
- `.public-surface-policy.toml` + `tools/check_public_surface.py` —
  repository-level guard that rejects known private identifiers and
  non-portable local paths before they enter the public snapshot.

## Invariants

- Every registered module is a folder with a `README.md` carrying a §3.0
  declaration block and a terminal `## Answer matrix` covering the
  question-set-v1.3 baseline (G1-G16) plus any declared overlays.
  `ova check --rubric` enforces this.
- Repo-level `tech_stack` / `coding_standards` / `evolution` /
  `governance` are inherited by every module unless its README declares a
  local override.
- Cross-references are markdown relative links — never custom syntax.
- `arch/index.yaml` reflects the folder tree exactly; any divergence is
  a bug in `ova sync`.
- Public examples use synthetic `example-*` / `sample-*` identities;
  real private repository, platform, ticket, and developer identifiers
  are rejected by the public-surface policy in CI.

## Current boundary

- OVA validates architecture artifacts; it does not generate their narrative.
- `ova audit` currently compares `foundation_seen` with the four repository
  foundation hashes. Arbitrary code-to-document drift detection is not yet
  implemented.
- The PostEdit hook reacts to changes under `arch/`; a code-only change still
  depends on the human or agent following the skill and updating the owning
  module README.
- No controlled benchmark result is claimed yet for coding-agent task success
  or token efficiency. The CLI's deterministic validation behavior is the
  current product claim.

## Where to start

- New contributor: read [tech_stack.md](tech_stack.md) →
  [coding_standards.md](coding_standards.md) → [ova CLI](ova/README.md).
- Picking up work: `ova todo list` and `ova roadmap list`.
- Auditing architecture state: `ova audit`, `ova check`, and
  `ova check --rubric`; interpret `audit` as foundation drift only.
- Open design questions we explicitly deferred:
  [deferred-design.md](deferred-design.md).
