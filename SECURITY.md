# Security Policy

## Supported versions

Security fixes target the latest published `0.x` release and the current
`main` branch while the project remains pre-1.0.

## Private reporting

Do not open a public issue for a suspected vulnerability.

Use GitHub's private vulnerability reporting page:

<https://github.com/cybopal/open-vibe-architecture/security/advisories/new>

Include a minimal reproduction, affected version or commit, configuration,
impact, and expected blast radius. If private vulnerability reporting is not
available, contact a repository maintainer through an existing private channel
before disclosing details publicly.

## Security-relevant surface

OVA is a local filesystem CLI. Important areas include:

- parsing untrusted markdown and YAML under `arch/`;
- path traversal or writes outside the selected architecture root;
- symlink behavior and cross-file module moves;
- atomicity and corruption resistance of machine-managed YAML state;
- packaging and release integrity;
- agent hooks or permission settings distributed with the repository.

The CLI makes no network calls and does not execute content from architecture
documents. Coding-agent hosts still have their own permission and sandbox
boundaries; OVA does not replace them.
