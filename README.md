# Open Vibe Architecture (OVA)

Open Vibe Architecture (OVA) is an architecture-as-markdown framework and
Python CLI for repositories where coding agents do a meaningful share of the
work. Humans and agents write the architecture; `ova` makes its structure,
references, state, and declared coverage machine-checkable.

Language: [English](README.md) | [简体中文](README.zh-CN.md)

![Open Vibe Architecture: humans review a clear architecture, and agents implement code from it](docs/assets/ova-architecture-flow.png)

## Why it exists

Architecture documents often fail in two ways: they omit decisions that only
surface during incidents, or they become internally inconsistent as a codebase
evolves. OVA addresses the parts that can be made deterministic without asking
a model to invent architectural truth.

It provides:

- A markdown system of record under `arch/`. Each canonical module is one
  narrative `README.md` with a declaration block and an answer matrix.
- A Python CLI that checks module topology, links, anchors, state-file
  references, and rubric coverage; it also performs atomic state mutations and
  cross-file module moves.
- A question-set rubric covering identity, constraints, decisions, runtime,
  communication, state, performance, failure, security, operability,
  compatibility, evolution, and risk.
- A Claude Code skill and PostEdit hook that put the workflow into an agent's
  normal edit loop.

OVA does not generate architecture prose. The human or coding agent remains
responsible for grounding every claim in the repository.

## Status and evidence

OVA is an experimental pre-1.0 alpha. The CLI is tested and usable today, but
the broader productivity claim is intentionally still open.

What is implemented and directly testable:

- structural and rubric validation with machine-actionable findings;
- atomic yaml state updates and forward-only schema migrations;
- module, feature, todo, and milestone bookkeeping;
- cross-reference rewriting for module moves;
- an automated test suite plus self-checking against this repository's `arch/`.

Current limits:

- `ova audit` detects drift in the four repository foundation documents. It
  does **not** yet detect arbitrary code changes that should have caused a
  module README update.
- The PostEdit hook checks edits that touch `arch/`; it cannot prove that a
  code-only change left the architecture accurate.
- We have not yet established, through a controlled benchmark, that injecting
  OVA documents improves coding-agent task success or token efficiency. That
  is a research question, not a release claim.
- PyPI publishing is prepared but not live yet; `pip install ova` is therefore
  not a supported installation path at this moment.

See [arch/evolution.md](arch/evolution.md#versioning) for the pre-1.0 change
policy.

## Five-minute try

Clone and install the development package:

```bash
git clone https://github.com/cybopal/open-vibe-architecture.git
cd open-vibe-architecture/ova
uv venv .venv
uv pip install -e .[dev]
cd ..
ova/.venv/bin/ova --help
```

Now run the included structural-check demonstration:

```bash
ova/.venv/bin/ova check --arch-root ova/examples/structural-check-demo/arch
```

The command is expected to exit `1` and report one broken link from
`widget/README.md` to `contracts.md`. Repair it and rerun:

```bash
printf '# Contracts\n' > ova/examples/structural-check-demo/arch/contracts.md
ova/.venv/bin/ova check --arch-root ova/examples/structural-check-demo/arch
```

The second check exits `0`. The demonstration is deliberately small and shows
the deterministic checker only; it is not a module-authoring template. Restore
the intentionally broken fixture when you are done:

```bash
rm ova/examples/structural-check-demo/arch/contracts.md
```

## Adopt it in a repository

For an existing codebase, begin with the bootstrap workflow in
[the open-vibe-architecture skill](.claude/skills/open-vibe-architecture/SKILL.md).
The important first decision is the module decomposition: modules should match
capabilities and normal PR scope, not blindly mirror source-layer directories.

At a high level:

1. Read the repository's identity, manifests, contribution rules, CI, and
   source-tree shape.
2. Create the five root documents under `arch/`: `overview.md`,
   `tech_stack.md`, `coding_standards.md`, `evolution.md`, and `governance.md`.
3. Agree on capability-shaped modules.
4. Author one `arch/<module>/README.md` per module using the §3.0 declaration
   and question-set-v1.3 answer matrix.
5. Run `ova sync`, then `ova check --rubric`.

The deprecated four-file module shape (`intent.md`, `structure.md`,
`semantics.md`, `physical.md`) should not be used for new modules.

## Repository map

```text
.claude/
  skills/open-vibe-architecture/    agent decision tree
  hooks/arch-check.sh               PostEdit validation hook

.public-surface-policy.toml         hashed private-identifier policy
tools/check_public_surface.py       public-snapshot policy checker

arch/
  overview.md                       repository architecture entry point
  question-set-v1.3.md              authoring and grading rubric
  index.yaml                        ova-managed module index
  <module>/README.md                declaration + narrative + answer matrix

ova/
  src/ova/                          CLI implementation
  tests/                            automated tests
  examples/structural-check-demo/   intentionally broken, runnable demo
  pyproject.toml                    package metadata
```

## Documentation

- [Architecture overview](arch/overview.md)
- [Question set v1.3](arch/question-set-v1.3.md)
- [OVA CLI architecture](arch/ova/README.md)
- [Rubric grader architecture](arch/ova/rubric/README.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## License

[Apache License 2.0](LICENSE).

## History

This repository previously contained a Python package named `fractal` and an
MCP-driven architecture workflow. That implementation was retired during the
milestone-0 rebuild. The rationale is preserved in
[arch/milestone0.md](arch/milestone0.md); the current product is the `arch/`
workflow plus the `ova` CLI.
