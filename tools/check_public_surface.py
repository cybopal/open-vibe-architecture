#!/usr/bin/env python3
"""Reject known private identifiers from the public repository surface."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / ".public-surface-policy.toml"
TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _repository_files() -> list[Path]:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        check=True,
        capture_output=True,
    )
    return [ROOT / raw.decode("utf-8") for raw in result.stdout.split(b"\0") if raw]


def _token_digests(value: str, max_ngram_size: int) -> set[str]:
    tokens = [token.lower() for token in TOKEN_RE.findall(value)]
    return {
        hashlib.sha256("/".join(tokens[start : start + size]).encode()).hexdigest()
        for size in range(1, min(max_ngram_size, len(tokens)) + 1)
        for start in range(len(tokens) - size + 1)
    }


def main() -> int:
    policy = tomllib.loads(POLICY_PATH.read_text(encoding="utf-8"))
    if policy.get("version") != 1:
        raise ValueError("unsupported public-surface policy version")

    max_ngram_size = policy.get("token_ngram_size", 1)
    if not isinstance(max_ngram_size, int) or not 1 <= max_ngram_size <= 4:
        raise ValueError("token_ngram_size must be an integer from 1 through 4")

    digest_rules: dict[str, str] = {}
    for item in policy.get("forbidden_token_digests", []):
        digest = item["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"rule {item['id']!r} has an invalid SHA-256 digest")
        if digest in digest_rules:
            raise ValueError(f"duplicate SHA-256 digest for rules {digest_rules[digest]!r} and {item['id']!r}")
        digest_rules[digest] = item["id"]

    pattern_rules = [
        (item["id"], item["description"], re.compile(item["pattern"])) for item in policy.get("forbidden_patterns", [])
    ]

    findings: set[tuple[Path, int, str, str]] = set()

    def scan(value: str, path: Path, line_number: int) -> None:
        for digest in _token_digests(value, max_ngram_size):
            if rule_id := digest_rules.get(digest):
                findings.add(
                    (
                        path,
                        line_number,
                        rule_id,
                        "known private identifier; use a synthetic example",
                    )
                )
        for rule_id, description, rule in pattern_rules:
            if rule.search(value):
                findings.add((path, line_number, rule_id, description))

    scanned = 0
    for absolute_path in _repository_files():
        relative_path = absolute_path.relative_to(ROOT)
        scan(relative_path.as_posix(), relative_path, 0)
        if absolute_path.is_symlink():
            payload = str(absolute_path.readlink()).encode()
        elif absolute_path.is_file():
            payload = absolute_path.read_bytes()
        else:
            continue
        if b"\0" in payload:
            continue
        scanned += 1
        for line_number, line in enumerate(payload.decode("utf-8", errors="replace").splitlines(), start=1):
            scan(line, relative_path, line_number)

    for path, line_number, rule_id, description in sorted(findings):
        print(f"{path}:{line_number}: {rule_id}: {description}", file=sys.stderr)
    if findings:
        print(f"public-surface policy: {len(findings)} finding(s)", file=sys.stderr)
        return 1

    rule_count = len(digest_rules) + len(pattern_rules)
    print(f"public-surface policy: ok ({scanned} text files, {rule_count} rules)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
