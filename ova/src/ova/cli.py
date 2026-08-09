"""ova CLI entrypoint.

This CLI is invoked by agents (Claude). Output is structured plain text;
no colors, no TUI, no interactive prompts. Errors include a next-action hint.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from ova.commands import ack as ack_cmd
from ova.commands import audit as audit_cmd
from ova.commands import board as board_cmd
from ova.commands import check as check_cmd
from ova.commands import feature as feature_cmd
from ova.commands import ls as ls_cmd
from ova.commands import refactor as refactor_cmd
from ova.commands import roadmap as roadmap_cmd
from ova.commands import set_module as set_cmd
from ova.commands import sync as sync_cmd
from ova.commands import todo as todo_cmd
from ova.paths import find_arch_root

app = typer.Typer(
    name="ova",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
    help="Architecture-as-md tooling for open-vibe-architecture.",
)


@app.callback()
def _root() -> None:
    """ova — agent-facing CLI; humans only read its output."""


def _resolve_arch_root(arch_root_opt: Path | None) -> Path:
    if arch_root_opt is not None:
        candidate = arch_root_opt.resolve()
        if not candidate.is_dir():
            raise typer.BadParameter(f"--arch-root path does not exist: {candidate}")
        return candidate
    try:
        return find_arch_root(Path.cwd())
    except FileNotFoundError as exc:
        raise typer.BadParameter(
            f"{exc}. Run from inside a repo containing an arch/ directory, or pass --arch-root."
        ) from exc


@app.command()
def sync(
    arch_root: Annotated[
        Path | None,
        typer.Option("--arch-root", help="Override arch/ root path (default: walk up from CWD)."),
    ] = None,
    prune: Annotated[
        bool,
        typer.Option("--prune", help="Remove index entries whose folders no longer exist on disk."),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Print the planned reconciliation without writing index.yaml."),
    ] = False,
) -> None:
    """Mirror arch/ folder topology into index.yaml.

    Adds new modules with completion=planned, refreshes foundation_hashes from
    disk, flags orphans (or removes them with --prune). Never touches user-owned
    fields on existing modules; for those use ``ova set`` / ``ova ack``.
    """
    root = _resolve_arch_root(arch_root)
    summary = sync_cmd.run(root, prune=prune, dry_run=dry_run)
    typer.echo(summary)


@app.command()
def check(
    arch_root: Annotated[
        Path | None,
        typer.Option("--arch-root", help="Override arch/ root path (default: walk up from CWD)."),
    ] = None,
    rubric: Annotated[
        bool,
        typer.Option("--rubric", help="Also run the question-set-v1.3 §6.2 lint over each module README.md."),
    ] = False,
) -> None:
    """Validate arch/ structure and cross-references.

    Reports each problem with a code and a fix hint. Exits with status 1 if any
    error-severity finding is present, else 0. Warnings (orphan index entries,
    unregistered modules, links escaping arch/) do not fail the run.

    With ``--rubric``, additionally grades every ``<module>/README.md`` against
    the question-set-v1.3 §6.2 rules (declaration block, answer-matrix coverage,
    answer-token validity, anchor resolution). The grade is schema-version-aware:
    READMEs declaring a schema older than v1.3 get an upgrade warning instead of
    a flood of missing-question errors.
    """
    root = _resolve_arch_root(arch_root)
    findings, exit_code = check_cmd.run(root)
    if rubric:
        from ova import rubric as rubric_mod

        rubric_findings = rubric_mod.grade_tree(root)
        findings = findings + rubric_findings
        if any(f.severity == "error" for f in rubric_findings):
            exit_code = 1
    typer.echo(check_cmd.render(findings, root))
    raise typer.Exit(code=exit_code)


@app.command(name="ls")
def list_modules(
    arch_root: Annotated[
        Path | None,
        typer.Option("--arch-root", help="Override arch/ root path."),
    ] = None,
    completion: Annotated[
        str | None,
        typer.Option(
            "--completion",
            help="Filter by completion: planned | partial | implemented | diverged | deprecated.",
        ),
    ] = None,
    json_out: Annotated[
        bool,
        typer.Option("--json", help="Emit machine-readable JSON instead of text."),
    ] = False,
) -> None:
    """List registered modules from index.yaml."""
    if completion is not None and completion not in ls_cmd.VALID_COMPLETIONS:
        raise typer.BadParameter(
            f"--completion must be one of {', '.join(ls_cmd.VALID_COMPLETIONS)}; got {completion!r}"
        )
    root = _resolve_arch_root(arch_root)
    typer.echo(ls_cmd.run(root, completion_filter=completion, as_json=json_out))


@app.command(name="set")
def set_command(
    module_id: Annotated[str, typer.Argument(help="Module id, i.e. relative path under arch/ (e.g. cli/parser).")],
    arch_root: Annotated[
        Path | None,
        typer.Option("--arch-root", help="Override arch/ root path."),
    ] = None,
    completion: Annotated[
        str | None,
        typer.Option(
            "--completion",
            help="Set completion: planned | partial | implemented | diverged | deprecated.",
        ),
    ] = None,
    summary: Annotated[
        str | None,
        typer.Option("--summary", help="Set the one-line summary string (use empty string to clear)."),
    ] = None,
    updated: Annotated[
        str | None,
        typer.Option("--updated", help="Set updated to an ISO date (YYYY-MM-DD) or 'today'."),
    ] = None,
) -> None:
    """Set user-owned fields (completion / summary / updated) on a module entry.

    No-op fields are skipped silently. The command is idempotent: rerunning with
    the same values produces a byte-identical index.yaml.
    """
    if completion is None and summary is None and updated is None:
        raise typer.BadParameter("specify at least one of --completion / --summary / --updated")
    root = _resolve_arch_root(arch_root)
    try:
        out = set_cmd.run(
            root,
            module_id=module_id,
            completion=completion,
            summary=summary,
            updated=updated,
        )
    except (FileNotFoundError, KeyError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(out)


@app.command()
def ack(
    module_id: Annotated[str, typer.Argument(help="Module id whose foundation_seen should be bumped.")],
    arch_root: Annotated[
        Path | None,
        typer.Option("--arch-root", help="Override arch/ root path."),
    ] = None,
    foundation: Annotated[
        list[str] | None,
        typer.Option(
            "--foundation",
            help="Foundation name to ack (repeatable): tech_stack | coding_standards | evolution | governance.",
        ),
    ] = None,
    ack_all: Annotated[
        bool,
        typer.Option("--all", help="Ack every foundation that currently has a hash."),
    ] = False,
) -> None:
    """Confirm a module has caught up with one or more foundation files.

    Bumps ``modules[module_id].foundation_seen[<name>]`` to the current
    ``foundation_hashes[<name>]``. Use after reviewing the foundation diff to
    declare the module either unaffected or now consistent.
    """
    root = _resolve_arch_root(arch_root)
    try:
        out = ack_cmd.run(
            root,
            module_id=module_id,
            foundations=foundation,
            ack_all=ack_all,
        )
    except (FileNotFoundError, KeyError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(out)


todo_app = typer.Typer(
    name="todo",
    help="Manage persistent todos in arch/todo.yaml.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)
app.add_typer(todo_app, name="todo")


def _wrap_todo(callable_):
    """Run a todo command, mapping common errors to a structured stderr message."""

    def _run(*args, **kwargs):
        try:
            out = callable_(*args, **kwargs)
        except (FileNotFoundError, KeyError, ValueError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(out)

    return _run


@todo_app.command(name="add")
def todo_add(
    module_id: Annotated[
        str, typer.Argument(help="Module id this todo belongs to (use empty string for cross-cutting).")
    ],
    title: Annotated[str, typer.Argument(help="One-line title (becomes H1 in the todo md).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    feature: Annotated[
        str | None, typer.Option("--feature", help="Parent feature id (e.g. F-001), written into todo md frontmatter.")
    ] = None,
    type_: Annotated[
        str | None,
        typer.Option(
            "--type",
            help="Todo type: feature / fix / refactor / chore / docs. Written into todo md frontmatter.",
        ),
    ] = None,
    notes: Annotated[
        str | None, typer.Option("--notes", help="Initial body for the ## Notes section in the todo md.")
    ] = None,
) -> None:
    """Create a new persistent todo. Writes both arch/todo.yaml entry and arch/todos/<id>.md skeleton."""
    root = _resolve_arch_root(arch_root)
    _wrap_todo(todo_cmd.add)(root, module_id=module_id, title=title, feature=feature, type_=type_, notes=notes)


@todo_app.command(name="done")
def todo_done(
    todo_id: Annotated[str, typer.Argument(help="Todo id (e.g. t-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Mark a todo as done; sets completed = today."""
    root = _resolve_arch_root(arch_root)
    _wrap_todo(todo_cmd.done)(root, todo_id=todo_id)


@todo_app.command(name="abandon")
def todo_abandon(
    todo_id: Annotated[str, typer.Argument(help="Todo id (e.g. t-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Mark a todo as abandoned (closed without delivery)."""
    root = _resolve_arch_root(arch_root)
    _wrap_todo(todo_cmd.abandon)(root, todo_id=todo_id)


@todo_app.command(name="move")
def todo_move(
    todo_id: Annotated[str, typer.Argument(help="Todo id (e.g. t-001).")],
    new_module: Annotated[str, typer.Argument(help="New module id.")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Reassign a todo to a different module."""
    root = _resolve_arch_root(arch_root)
    _wrap_todo(todo_cmd.move)(root, todo_id=todo_id, new_module=new_module)


@todo_app.command(name="link-mr")
def todo_link_mr(
    todo_id: Annotated[str, typer.Argument(help="Todo id (e.g. t-001).")],
    mr_url: Annotated[str, typer.Argument(help="MR / PR URL.")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Attach an MR / PR URL to a todo."""
    root = _resolve_arch_root(arch_root)
    _wrap_todo(todo_cmd.link_mr)(root, todo_id=todo_id, mr_url=mr_url)


@todo_app.command(name="set-feature")
def todo_set_feature(
    todo_id: Annotated[str, typer.Argument(help="Todo id (e.g. t-001).")],
    feature_id: Annotated[
        str | None,
        typer.Argument(help="Feature id to link (e.g. F-001). Omit when using --clear."),
    ] = None,
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    clear: Annotated[
        bool,
        typer.Option("--clear", help="Remove the feature link from this todo's md frontmatter."),
    ] = False,
) -> None:
    """Set or clear the ``feature:`` frontmatter on a todo md.

    Symmetric to ``todo add --feature``: lets you retro-link an existing todo
    or change its feature association after the fact. Validates that the
    target feature id exists in features.yaml.
    """
    if clear and feature_id is not None:
        raise typer.BadParameter("--clear takes no feature_id argument")
    if not clear and feature_id is None:
        raise typer.BadParameter("provide a feature_id or pass --clear")
    root = _resolve_arch_root(arch_root)
    _wrap_todo(todo_cmd.set_feature)(root, todo_id=todo_id, feature_id=None if clear else feature_id)


@todo_app.command(name="list")
def todo_list(
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    show_all: Annotated[bool, typer.Option("--all", help="Include done and abandoned.")] = False,
    module: Annotated[str | None, typer.Option("--module", help="Filter by module id.")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON instead of text.")] = False,
) -> None:
    """List persistent todos. Default: open todos only."""
    root = _resolve_arch_root(arch_root)
    typer.echo(
        todo_cmd.list_todos(
            root,
            show_all=show_all,
            module_filter=module,
            as_json=json_out,
        )
    )


roadmap_app = typer.Typer(
    name="roadmap",
    help="Manage milestones in arch/roadmap.yaml.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)
app.add_typer(roadmap_app, name="roadmap")


def _wrap_roadmap(callable_):
    def _run(*args, **kwargs):
        try:
            out = callable_(*args, **kwargs)
        except (FileNotFoundError, KeyError, ValueError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(out)

    return _run


@roadmap_app.command(name="add")
def roadmap_add(
    title: Annotated[str, typer.Argument(help="Milestone title.")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    target_date: Annotated[
        str | None,
        typer.Option("--target-date", help="ISO date (YYYY-MM-DD) or 'today'; optional."),
    ] = None,
    notes: Annotated[str | None, typer.Option("--notes")] = None,
    feature: Annotated[
        list[str] | None,
        typer.Option(
            "--feature",
            help="Feature id to pre-attach (repeatable). Each id must exist in features.yaml.",
        ),
    ] = None,
) -> None:
    """Add a milestone with status=planned. Auto-assigns id (m-NNN)."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.add)(root, title=title, target_date=target_date, notes=notes, features=feature or [])


@roadmap_app.command(name="attach")
def roadmap_attach(
    milestone_id: Annotated[str, typer.Argument(help="Milestone id (e.g. m-001).")],
    feature_ids: Annotated[list[str], typer.Argument(help="One or more feature ids to attach (e.g. F-001 F-002).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Attach features to a milestone. Idempotent; refuses on done/cancelled milestones."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.attach)(root, milestone_id=milestone_id, feature_ids=feature_ids)


@roadmap_app.command(name="detach")
def roadmap_detach(
    milestone_id: Annotated[str, typer.Argument(help="Milestone id (e.g. m-001).")],
    feature_ids: Annotated[
        list[str], typer.Argument(help="One or more feature ids to detach (must currently be attached).")
    ],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Detach features from a milestone. Loud: errors if any id isn't attached."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.detach)(root, milestone_id=milestone_id, feature_ids=feature_ids)


@roadmap_app.command(name="show")
def roadmap_show(
    milestone_id: Annotated[str, typer.Argument(help="Milestone id (e.g. m-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON instead of text.")] = False,
) -> None:
    """Show milestone metadata + the list of attached features with their current status."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.show)(root, milestone_id=milestone_id, as_json=json_out)


@roadmap_app.command(name="start")
def roadmap_start(
    milestone_id: Annotated[str, typer.Argument(help="Milestone id (e.g. m-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Mark milestone as in_progress."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.start)(root, milestone_id=milestone_id)


@roadmap_app.command(name="complete")
def roadmap_complete(
    milestone_id: Annotated[str, typer.Argument(help="Milestone id (e.g. m-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Mark milestone as done; sets completed_date = today."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.complete)(root, milestone_id=milestone_id)


@roadmap_app.command(name="cancel")
def roadmap_cancel(
    milestone_id: Annotated[str, typer.Argument(help="Milestone id (e.g. m-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Mark milestone as cancelled."""
    root = _resolve_arch_root(arch_root)
    _wrap_roadmap(roadmap_cmd.cancel)(root, milestone_id=milestone_id)


@roadmap_app.command(name="list")
def roadmap_list(
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    show_all: Annotated[bool, typer.Option("--all", help="Include done and cancelled.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON instead of text.")] = False,
) -> None:
    """List milestones. Default: planned and in_progress only."""
    root = _resolve_arch_root(arch_root)
    typer.echo(roadmap_cmd.list_milestones(root, show_all=show_all, as_json=json_out))


refactor_app = typer.Typer(
    name="refactor",
    help="Path / id refactors that touch multiple files atomically.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)
app.add_typer(refactor_app, name="refactor")


@refactor_app.command(name="mv")
def refactor_mv(
    old_module_id: Annotated[str, typer.Argument(help="Source module id (relative path under arch/).")],
    new_module_id: Annotated[str, typer.Argument(help="Destination module id (relative path under arch/).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
) -> None:
    """Move a module folder and rewrite every relative-link reference.

    Updates index.yaml (re-keys the entry plus any submodule entries) and
    todo.yaml (rewrites ``module:`` references). Anchors are preserved. Run
    ``ova check`` afterwards to confirm zero broken links.
    """
    root = _resolve_arch_root(arch_root)
    try:
        result = refactor_cmd.run(
            root,
            old_module_id=old_module_id,
            new_module_id=new_module_id,
        )
    except (FileNotFoundError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(refactor_cmd.render(result, root))


@app.command()
def audit(
    arch_root: Annotated[
        Path | None,
        typer.Option("--arch-root", help="Override arch/ root path."),
    ] = None,
) -> None:
    """Surface foundation-drift signals.

    For each module whose ``foundation_seen`` differs from current
    ``foundation_hashes`` in index.yaml, report a high- or low-confidence drift
    signal. High = the module explicitly references the foundation file;
    low = the module merely inherits implicitly. The agent (or human reviewer)
    decides per-module whether to update or ack. Exit code is 1 if any drift,
    else 0.
    """
    root = _resolve_arch_root(arch_root)
    signals, current_hashes, exit_code = audit_cmd.run(root)
    typer.echo(audit_cmd.render(signals, current_hashes, root))
    raise typer.Exit(code=exit_code)


# ---- ova feature subapp ---------------------------------------------------- #


feature_app = typer.Typer(
    name="feature",
    help="Manage features in arch/features/<id>.md + arch/features.yaml.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)
app.add_typer(feature_app, name="feature")


def _wrap_feature(callable_):
    def wrapped(*args, **kwargs):
        try:
            out = callable_(*args, **kwargs)
        except (FileNotFoundError, KeyError, ValueError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(out)

    return wrapped


@feature_app.command(name="add")
def feature_add(
    title: Annotated[str, typer.Argument(help="One-line feature title (becomes H1 in the feature md).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    module: Annotated[
        list[str] | None,
        typer.Option(
            "--module",
            help="Module id this feature touches (repeatable). Written into modules: frontmatter list.",
        ),
    ] = None,
    tag: Annotated[
        list[str] | None,
        typer.Option("--tag", help="Free-form tag (repeatable). Written into tags: frontmatter list."),
    ] = None,
    description: Annotated[
        str | None,
        typer.Option("--description", help="Initial body for the ## Description section."),
    ] = None,
    milestone: Annotated[
        str | None,
        typer.Option(
            "--milestone",
            help="Sugar: also attach the new feature to this milestone (m-NNN) in one step.",
        ),
    ] = None,
) -> None:
    """Create a feature. Writes arch/features.yaml entry + arch/features/F-NNN.md skeleton."""
    root = _resolve_arch_root(arch_root)
    _wrap_feature(feature_cmd.add)(
        root,
        title=title,
        modules=module or [],
        tags=tag or [],
        description=description,
        milestone=milestone,
    )


@feature_app.command(name="show")
def feature_show(
    feature_id: Annotated[str, typer.Argument(help="Feature id (e.g. F-001).")],
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON instead of md.")] = False,
) -> None:
    """Show a feature's md content + derived status (ticked / total acceptance bullets)."""
    root = _resolve_arch_root(arch_root)
    _wrap_feature(feature_cmd.show)(root, feature_id=feature_id, as_json=json_out)


@feature_app.command(name="list")
def feature_list(
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    status: Annotated[
        str | None,
        typer.Option(
            "--status",
            help="Filter by derived status: unspecified | unverified | partial | verified.",
        ),
    ] = None,
    module: Annotated[
        str | None,
        typer.Option("--module", help="Filter to features whose modules: list contains this module id."),
    ] = None,
    tag: Annotated[
        str | None,
        typer.Option("--tag", help="Filter to features whose tags: list contains this tag."),
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")] = False,
) -> None:
    """List features with derived status (acceptance tick count)."""
    root = _resolve_arch_root(arch_root)
    _wrap_feature(feature_cmd.list_features)(
        root,
        status_filter=status,
        module_filter=module,
        tag_filter=tag,
        as_json=json_out,
    )


# ---- ova board ------------------------------------------------------------- #


@app.command(name="board")
def board_command(
    arch_root: Annotated[Path | None, typer.Option("--arch-root")] = None,
    by: Annotated[
        str,
        typer.Option(
            "--by",
            help="Grouping perspective: milestone | feature | tag | module | status | flat.",
        ),
    ] = "milestone",
    json_out: Annotated[bool, typer.Option("--json", help="Emit a structured JSON snapshot.")] = False,
) -> None:
    """Render a markdown / json board over milestones, features, todos.

    Pure read; never mutates state. The ``--by`` flag picks the grouping;
    ``--json`` emits the same data as a structured snapshot suitable for
    feeding into Linear / GitHub Projects bridges.
    """
    if by not in board_cmd.VALID_BY:
        raise typer.BadParameter(f"--by must be one of {', '.join(board_cmd.VALID_BY)}; got {by!r}")
    root = _resolve_arch_root(arch_root)
    typer.echo(board_cmd.render(root, by=by, as_json=json_out))
