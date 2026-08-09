# Structural check demonstration

This fixture is intentionally broken. It demonstrates the deterministic
link check without asking you to author a complete architecture module.

From the repository root:

```bash
ova/.venv/bin/ova check --arch-root ova/examples/structural-check-demo/arch
```

Expected result: one `broken_link` error for `widget/README.md` pointing at the
missing root document `contracts.md`.

Repair the link target and rerun:

```bash
printf '# Contracts\n' > ova/examples/structural-check-demo/arch/contracts.md
ova/.venv/bin/ova check --arch-root ova/examples/structural-check-demo/arch
```

The second command exits successfully. This is a diagnostic fixture, not a
rubric-complete module-authoring template. Restore the intentionally broken
fixture when you are done:

```bash
rm ova/examples/structural-check-demo/arch/contracts.md
```
