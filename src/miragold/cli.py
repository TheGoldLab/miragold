# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Command-line entry point: ``miragold``."""

from __future__ import annotations

import argparse
import getpass
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from miragold import (
    check,
    compare,
    derive,
    equations,
    extract,
    feedback,
    guide,
    layout,
    materials,
    mira,
    osf,
    report,
    segment,
    server,
    settings,
    show,
    steps,
)
from miragold.handoffs import answer_dir, paste_back
from miragold.paragraphs import PARAGRAPHS
from miragold.words import plural


def _default_reviewer() -> str:
    try:
        name = subprocess.run(
            ["git", "config", "user.name"],
            capture_output=True,
            encoding="utf-8",
            check=False,
        ).stdout.strip()
    except OSError:
        name = ""
    return name or getpass.getuser()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="miragold",
        description="Audit a paper together with its code and data. Every command "
        "works on one audit's folder (its workspace): the current folder, unless "
        "you name another.",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    def command(name: str, help: str) -> argparse.ArgumentParser:
        return commands.add_parser(name, help=help, description=help)

    command(
        "audit",
        "the guided audit: takes you through every step in order, and picks up "
        "where you left off; makes the folder if it does not exist",
    )
    ex = command(
        "extract",
        f"write the paper's paragraphs to {PARAGRAPHS}, from the publisher's XML, "
        "the authors' Word file, or the PDF",
    )
    ex.add_argument(
        "--replace",
        action="store_true",
        help="replace an existing paragraphs file (it may hold your corrections)",
    )
    ex.add_argument(
        "--grobid",
        metavar="URL",
        help="read the PDF with the GROBID server at URL, if there is no "
        "publisher's XML or Word file (default: the manifest's settings › extract › grobid)",
    )
    ho = command(
        "handoff", "write the files to give an assistant for one step of the audit"
    )
    ho.add_argument("step", choices=list(steps.STEPS), help="the step")
    ho.add_argument(
        "--script",
        action="append",
        dest="scripts",
        metavar="FILE",
        default=[],
        help="docs: a script the run will start, relative to materials/, whose "
        "opening comment is read too; repeat for more (adds to the manifest's "
        "settings › run › scripts)",
    )
    ho.add_argument(
        "--max-chars",
        type=int,
        metavar="N",
        default=segment.MAX_CHARS,
        help=f"segment and decompose: paragraph text per file (default: "
        f"{segment.MAX_CHARS})",
    )
    im = command(
        "import", "check an assistant's reply to a handoff, and save it if it passes"
    )
    im.add_argument("step", choices=list(steps.STEPS), help="the step")
    im.add_argument("reply", type=Path, help="the reply, saved as a text file")
    im.add_argument(
        "--by",
        required=True,
        help="who or what wrote the reply: your name, or the assistant's (with its model, if known)",
    )
    im.add_argument(
        "--handoff", help="the handoff it answers (default: worked out from the reply)"
    )
    im.add_argument(
        "--replace",
        action="store_true",
        help="replace the accepted answer to --handoff with this reply, if it "
        "passes; the old one is kept if it does not",
    )
    command(
        "materials",
        f"list every file in materials/, with what each data file holds, and "
        f"what the code reads, in {materials.LIST}",
    )
    command(
        "record",
        f"build the record, {compare.RECORD}, from the accepted answers (not for "
        f"an audit with its own {compare.SCRIPT})",
    )
    command(
        "check",
        "check every quote, code line, checksum, and value in the record against "
        "the materials, and list checkable statements no claim covers; if it "
        "passes, write the report again",
    )
    sh = command(
        "show",
        "print everything the audit holds on one claim: what each source says, "
        "the findings, the gaps that name it, and the review actions on it; "
        "with no claim named, list every claim",
    )
    sh.add_argument(
        "claim", nargs="?", help="the claim's ID, e.g. R1.2.a; leave out for the list"
    )
    command(
        "report",
        f"write the report page, {report.PAGE}: the paper beside a card for each "
        "claim, from the reviewed record",
    )
    command(
        "export",
        f"write {mira.EXPORT}: a Verification record for each checked claim, for "
        "tools that read MIRA claim graphs",
    )
    rv = command(
        "review",
        "show the report in your browser, with review actions on each claim and "
        "finding (served on this computer only)",
    )
    rv.add_argument(
        "--reviewer", metavar="NAME", help="your name (default: git's user.name)"
    )
    rv.add_argument("--port", type=int, default=8765, help="(default: 8765)")
    command(
        "equations",
        "write work/equations.html: each display equation as printed, beside your "
        "typed-in version from derivations/equations.yaml",
    )
    of = command(
        "osf",
        f"download an OSF project's files, checking each one, and list them in "
        f"{osf.LISTING}",
    )
    of.add_argument("link", help="the project's link, e.g. https://osf.io/<id>/")
    of.add_argument("dest", type=Path, help="the folder to put the files in")
    of.add_argument(
        "--list",
        action="store_true",
        help="only list the files and their sizes; download nothing",
    )
    size = of.add_mutually_exclusive_group()
    size.add_argument(
        "--max-mb",
        type=float,
        default=osf.MAX_BYTES / 1e6,
        help="leave out files larger than this, in MB "
        f"(default: {osf.MAX_BYTES / 1e6:g})",
    )
    size.add_argument(
        "--all", action="store_true", help="download every file, whatever its size"
    )
    fb = command(
        "feedback",
        "show the latest feedback report and how to send it (nothing is sent)",
    )
    fb.add_argument(
        "--include",
        type=Path,
        help="add this file's text to the report, marked as audit material",
    )
    for name, sub in commands.choices.items():
        if name != "osf":  # after the command's own positional arguments
            sub.add_argument(
                "workspace",
                type=Path,
                nargs="?",
                default=Path("."),
                help="the audit's folder (default: the current folder)",
            )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = _parser()
    args, extra = parser.parse_known_args(argv)
    # Python before 3.12.7, and 3.13.0, leave a folder named after an option
    # (`import derive reply.txt --by T audit`) unread
    lone = len(extra) == 1 and not extra[0].startswith("-")
    if lone and getattr(args, "workspace", None) == Path("."):
        args.workspace, extra = Path(extra[0]), []
    if extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")
    # `show my-audit`: the one argument is the workspace, not a claim
    if (
        args.command == "show"
        and args.claim
        and args.workspace == Path(".")
        and Path(args.claim).is_dir()
    ):
        args.claim, args.workspace = None, Path(args.claim)
    if args.command == "osf":
        _osf(args.link, args.dest, args.list, None if args.all else args.max_mb)
        return
    workspace = args.workspace
    # a missing or malformed file is the user's to fix: say which, in a line
    try:
        if args.command == "audit":
            if guide.Guide(workspace).run() == "inside a workspace":
                raise SystemExit(1)
        elif args.command == "extract":
            _recorded(
                workspace,
                "extract",
                "extract",
                lambda: _extract(workspace, args.replace, args.grobid),
            )
        elif args.command == "handoff":
            _recorded(
                workspace,
                "handoff",
                args.step,
                lambda: _handoff(args.step, workspace, args.max_chars, args.scripts),
            )
        elif args.command == "import":
            _recorded(
                workspace,
                "import",
                args.step,
                lambda: _import(
                    args.step,
                    workspace,
                    args.reply,
                    args.by,
                    args.handoff,
                    args.replace,
                ),
            )
        elif args.command == "materials":
            materials.write_list(workspace, settings.load(workspace))
            print(f"Wrote {materials.LIST}.")
        elif args.command == "record":
            path = compare.write_record(workspace, settings.load(workspace))
            print(f"Wrote {path.relative_to(workspace).as_posix()}.")
        elif args.command == "check":
            result = check.run(workspace)
            print(check.describe(result))
            if not result.passed:
                raise SystemExit(1)
            page = report.write(workspace).resolve()
            print(f"Wrote the report again, with these results:\n{page}")
        elif args.command == "show":
            print(
                show.render(workspace, args.claim)
                if args.claim
                else show.list_claims(workspace),
                end="",
            )
        elif args.command == "report":
            page = report.write(workspace).resolve()
            print(
                f"Wrote the report. To read it, open this file in your browser:\n{page}"
            )
        elif args.command == "export":
            path, n = mira.write(workspace)
            print(
                f"Wrote {plural(n, 'Verification record')} to "
                f"{path.relative_to(workspace).as_posix()}."
            )
        elif args.command == "review":
            server.serve(
                workspace, args.reviewer or _default_reviewer(), port=args.port
            )
        elif args.command == "equations":
            print(equations.write_page(workspace))
        elif args.command == "feedback":
            if args.include:
                path = feedback.include(workspace, args.include)
                print(
                    f"Added {args.include.name} to {path.relative_to(workspace).as_posix()}.\n"
                )
            print(feedback.explain(workspace))
    except (FileNotFoundError, ValueError) as e:
        raise SystemExit(str(e)) from e


def _recorded(workspace: Path, command: str, step: str, run) -> None:
    """Run a step's command and add what happened to the feedback report.

    ``run`` returns ``(outcome, problems, handoff)``; problems mean the reply
    was sent back, and the command exits with status 1.
    """
    if not (workspace / settings.MANIFEST).is_file():
        if run()[1]:
            raise SystemExit(1)
        return
    start = time.monotonic()
    try:
        outcome, problems, handoff = run()
    except Exception as e:
        feedback.record(
            workspace,
            command,
            step=step,
            outcome="failed",
            seconds=time.monotonic() - start,
            error=e,
        )
        raise
    feedback.record(
        workspace,
        command,
        step=step,
        outcome=outcome,
        seconds=time.monotonic() - start,
        problems=problems,
        handoff=handoff,
    )
    if problems:
        raise SystemExit(1)


def _approve_run(script: Path, concerns: Sequence[str]) -> bool:
    if not sys.stdin.isatty():  # no one at a terminal to agree: never wait
        print(
            f"The reply passed its checks. Its script, saved as {script}, waits for "
            f"a person to read it. {derive.concerns_text(concerns)}"
        )
        return False
    try:
        answer = input(
            f"The reply passed its checks. Its script is saved as {script}. "
            f"{derive.concerns_text(concerns)}{derive.RUN_WARNING} Run it now? [y/N] "
        )
    except EOFError:  # no one at a terminal to agree, so it is not run
        print()
        return False
    return answer.strip().lower() in ("y", "yes")


def _osf(link: str, dest: Path, only_list: bool, max_mb: float | None) -> None:
    node = osf.node_id(link)
    if node is None:
        raise SystemExit(f"not an OSF project link: {link}")
    try:
        files = osf.list_files(node)
    except OSError as e:
        raise SystemExit(f"could not list OSF project {node}: {e}") from e
    if only_list:
        for f in files:
            print(f"{osf.human_size(f.size):>10}  {f.path}")
        total = osf.human_size(sum(f.size for f in files))
        print(f"{plural(len(files), 'file')}, {total}")
        return
    max_bytes = None if max_mb is None else int(max_mb * 1e6)
    try:
        result = osf.fetch(node, dest, max_bytes, files=files)
    except (OSError, ValueError) as e:
        raise SystemExit(
            f"the download stopped ({e}); run the same command again to pick "
            "up where it stopped"
        ) from e
    print(f"{result.describe()} The list is in {dest / osf.LISTING}.")


def _extract(workspace: Path, replace: bool, server: str | None):
    if (workspace / PARAGRAPHS).is_file() and not replace:
        print(
            f"{PARAGRAPHS} is already there and may hold your corrections, so it "
            "was left as it is. Add --replace to write it again."
        )
        return "nothing to do", [], None
    s = settings.load(workspace)
    if missing := settings.missing_paper(workspace, s, "extract"):
        raise FileNotFoundError(missing)
    result = extract.extract(
        workspace, s.manuscript, server or s.grobid, s.supplement, s.tables
    )
    print(extract.describe(result))
    if note := layout.rough_note(workspace):
        print(note)
    return f"wrote ({result.route})", [], None


def _handoff(step: str, workspace: Path, max_chars: int, scripts: Sequence[str] = ()):
    run = steps.Run(workspace, max_chars=max_chars, scripts=scripts)
    try:
        written = steps.STEPS[step].write(run)
    except steps.NotReady as e:
        print(e)
        return "nothing to do", [], None
    if not written:
        print(f"Nothing to hand off for {step}: every item has an accepted answer.")
        return "nothing to do", [], None
    print(
        f"Wrote {plural(len(written), 'file')} to give your assistant, one at a time:"
    )
    for path in written:
        print(f"  {path.relative_to(workspace).as_posix()}")
    if later := steps.STEPS[step].later(run):
        print(later)
    print(
        "\nFor each one: paste the whole file into the chat (or attach it), save the"
        "\nreply as a text file, and give it to the tool to check:"
        f"\n  miragold import {step} <reply file> --by <who wrote it>"
    )
    return f"wrote {len(written)}", [], None


def _import(
    step: str,
    workspace: Path,
    reply: Path,
    by: str,
    handoff: str | None,
    replace: bool = False,
):
    if not replace:
        return _import_reply(step, workspace, reply, by, handoff)
    if handoff is None:
        raise SystemExit(
            "--replace needs --handoff: the task whose answer it replaces."
        )
    old = answer_dir(workspace, step) / f"{handoff}.json"
    if not old.is_file():
        raise SystemExit(
            f"{handoff} has no accepted answer to replace; import the reply "
            "without --replace."
        )
    # set aside while the reply is checked, so the task waits again; put back
    # unless the new answer is saved in its place
    aside = old.with_name(old.name + ".replaced")
    old.rename(aside)
    replaced = False
    try:
        outcome = _import_reply(step, workspace, reply, by, handoff)
    finally:
        replaced = old.is_file()
        if replaced:
            aside.unlink()
        else:
            aside.rename(old)
    if replaced:
        print(
            f"The answer to {handoff} was replaced. Steps after {step} keep what "
            "they built from the old one until they are redone."
        )
    else:
        print(f"The accepted answer to {handoff} is kept.")
    return outcome


def _import_reply(
    step: str, workspace: Path, reply: Path, by: str, handoff: str | None
):
    the = steps.STEPS[step]
    run = steps.Run(
        workspace,
        approve=_approve_run,
        announce=lambda p: print(f"Running {p} (it passed the script checks) ..."),
    )
    pending = the.pending(run)
    saved, problems = the.import_answer(
        run, reply.read_text(encoding="utf-8"), by, handoff
    )
    if problems:
        print(
            f"The reply has {plural(len(problems), 'problem')} and was not saved. "
            "Paste the text\nbetween the lines back to the assistant, then import "
            "its new reply.\n"
        )
        print(paste_back(problems))
        guess = handoff or (pending[0].name if len(pending) == 1 else None)
        return "sent back", problems, guess
    if saved is None:  # a script the user did not agree to run
        name = handoff or (pending[0].name if len(pending) == 1 else "<task>")
        print(
            "The script was not run, so the reply is not saved and the task is not "
            "done. A person must read the script and agree, by running in a "
            f"terminal:\n  miragold import {step} {reply} {workspace} --handoff "
            f'{name} --by "{by}"'
        )
        return "not run", [], handoff
    if (asked := the.after_import(run, saved)) is not None:
        print(asked)
        _handoff(step, workspace, 0)
        return "asked for code", [], saved.stem
    accepted = the.module.Accepted.model_validate_json(
        saved.read_text(encoding="utf-8")
    )
    print(
        f"Accepted {accepted.handoff}: {the.describe(accepted)}, saved to "
        f"{saved.relative_to(workspace).as_posix()}."
    )
    if left := the.left(accepted):
        print("Left for you:\n" + "\n".join(f"- {line}" for line in left))
    if waiting := the.pending(run):
        print(
            f"{plural(len(waiting), 'other task')} still {'waits' if len(waiting) == 1 else 'wait'}."
        )
    elif the.next_hint is not None:
        print(
            the.next_hint
            or f"Next: run miragold handoff {step} for anything left to do."
        )
    return "accepted", [], accepted.handoff
