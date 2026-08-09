#!/usr/bin/env bash
#
# PostToolUse hook: run `ova check` after edits that touch arch/, and feed the
# result back to Claude as additionalContext so the model actually reads it.
# Self-disables when arch/index.yaml does not exist (i.e. this repo has not
# yet been initialized for ova).
#
# Surfacing convention (Claude Code PostToolUse):
#   - exit 0 + JSON { hookSpecificOutput: { hookEventName, additionalContext } }
#     on stdout  ->  injected into the agent's context as a system reminder.
#   - exit 0 + empty stdout                                ->  silent.
# We stay silent on clean checks (no findings) to avoid context noise; we
# surface every finding (errors AND warnings) when ova check reports any.
#
set -uo pipefail

input="$(cat)"

# Resolve project root: prefer the env var Claude Code provides; else git.
project_dir="${CLAUDE_PROJECT_DIR:-}"
if [[ -z "$project_dir" ]]; then
    project_dir="$(git rev-parse --show-toplevel 2>/dev/null || true)"
fi
if [[ -z "$project_dir" ]]; then
    exit 0
fi

# Skip until the arch/ tree has been initialized for ova.
if [[ ! -f "$project_dir/arch/index.yaml" ]]; then
    exit 0
fi

# Decide whether to run ova check on this edit.
file_path=""
if command -v jq >/dev/null 2>&1; then
    file_path="$(printf '%s' "$input" | jq -r '.tool_input.file_path // .tool_input.path // empty' 2>/dev/null || true)"
fi

run_check="no"
case "$file_path" in
    */arch/*|arch/*)
        run_check="yes"
        ;;
esac

# Fallback: if we could not extract a file path (e.g. MultiEdit, Bash) but the
# raw input mentions arch/, run anyway. Cheap and conservative.
if [[ "$run_check" == "no" && "$input" == *"/arch/"* ]]; then
    run_check="yes"
fi

if [[ "$run_check" == "no" ]]; then
    exit 0
fi

# Find the ova binary: prefer the project's local venv, fall back to PATH.
ova_bin=""
if [[ -x "$project_dir/ova/.venv/bin/ova" ]]; then
    ova_bin="$project_dir/ova/.venv/bin/ova"
elif command -v ova >/dev/null 2>&1; then
    ova_bin="ova"
else
    # ova missing is a setup problem the agent should know about.
    if command -v jq >/dev/null 2>&1; then
        jq -n --arg ctx "ova: command not available; skipping arch check (run \`uv pip install -e ova[dev]\` from the ova/ directory)" \
            '{hookSpecificOutput:{hookEventName:"PostToolUse",additionalContext:$ctx}}'
    fi
    exit 0
fi

# Run ova check; capture stdout+stderr together.
output="$("$ova_bin" check --arch-root "$project_dir/arch" 2>&1 || true)"

# If the check is clean (0 errors AND 0 warnings), stay silent.
# Otherwise surface the full output via additionalContext.
if [[ "$output" == *"0 errors, 0 warnings"* ]]; then
    exit 0
fi

if command -v jq >/dev/null 2>&1; then
    jq -n --arg ctx "$output" \
        '{hookSpecificOutput:{hookEventName:"PostToolUse",additionalContext:$ctx}}'
else
    # Fall back to a hand-rolled JSON if jq is missing. Escape backslashes,
    # quotes, control chars conservatively.
    escaped=$(printf '%s' "$output" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')
    printf '{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":%s}}\n' "$escaped"
fi

exit 0
