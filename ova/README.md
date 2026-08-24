# Open Vibe Architecture (OVA)

The deterministic Python CLI for the
[Open Vibe Architecture](https://github.com/cybopal/open-vibe-architecture)
architecture-as-markdown workflow.

`ova` validates architecture markdown and owns its machine-managed state. It
is designed for coding agents and humans who want architecture decisions to be
reviewable without making a model the source of truth.

## Status

Experimental pre-1.0 alpha. Version `0.1.0` is prepared but has not yet been
published to PyPI. The supported installation path for now is a development
checkout.

## Install from a checkout

```bash
git clone https://github.com/cybopal/open-vibe-architecture.git
cd open-vibe-architecture/ova
uv venv .venv
uv pip install -e .[dev]
.venv/bin/ova --help
```

Requires Python 3.12 or newer. `pip install ova` will become supported only
after the first PyPI publication is complete.

## Commands

```text
ova sync                    mirror module folders into index.yaml
ova check                   validate structure, links, anchors, and references
ova check --rubric          grade declarations and answer matrices
ova ls                      list registered modules
ova audit                   surface foundation-document drift
ova set / ova ack           update module-owned state
ova todo / feature          manage work items and acceptance state
ova roadmap / board         manage and inspect milestones
ova refactor mv <old> <new> move a module and rewrite references
```

Every command's `--help` describes when to call it. Output is deliberately
pipe-safe: data goes to stdout, diagnostics to stderr, with no colors, spinners,
or interactive prompts.

Exit codes:

- `0`: success;
- `1`: validation or operation failure;
- `2`: command-line usage error.

## Current boundary

The CLI checks the architecture artifacts themselves. `ova audit` currently
compares module acknowledgements with the four foundation-document hashes; it
does not inspect arbitrary source-code changes or prove that a module README is
still code-faithful. The supplied agent workflow is responsible for reading and
updating architecture during code changes.

No controlled benchmark result is claimed for coding-agent success rate or
token efficiency.

## License

[Apache License 2.0](LICENSE).
