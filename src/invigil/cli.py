"""`invigil` command-line entry point.

    invigil score [PATH] [--format text|json|markdown|badge] [--min-gate G4]
                  [--enforce] [--output FILE]

Exit codes:
    0  scorecard produced; gate satisfied (or report-only mode)
    1  --enforce (or config enforce=true) and below the min gate; or `--fix` changed files
    2  usage / IO error
    3  refused/unavailable: `--fix` under CI (CI-lockout), or `mcp` without
       the optional [mcp] extra installed

Report-first is the default: without --enforce the command always exits 0, so
it can be wired into CI as a comment-and-badge step before it ever blocks a PR.
"""

from __future__ import annotations

import argparse
import glob
import json
import shlex
import sys
from dataclasses import replace
from itertools import islice
from pathlib import Path

from . import __version__, engine
from .checks import GROUPS, LAYERS
from .config import InvigilConfig
from .context import Context
from .model import GATES, Scorecard, Status
from .report import RENDERERS, STRANGER_RENDERERS


def score(
    path: Path,
    *,
    only_layers: set[str] | None = None,
    only_groups: set[str] | None = None,
    offline: bool | None = None,
    profile: str | None = None,
) -> tuple[Scorecard, InvigilConfig]:
    """Score `path`. `only_layers`/`offline` = None means "defer to the repo's
    profile"; an explicit value overrides it (e.g. a CLI flag)."""
    from .checks import run_all  # imported here so registration happens once

    config = InvigilConfig.load(path)
    if profile:
        config.profile = profile
    eff = engine.resolve(config)
    layers = eff.only_layers if only_layers is None else only_layers
    off = eff.offline if offline is None else offline
    ctx = Context(repo=path, config=config)
    results = run_all(ctx, only_layers=layers, only_groups=only_groups, offline=off)
    # Apply per-check weight/mandatory overrides without mutating the registry.
    results = [replace(r, check=eff.adjust(r.check)) for r in results]
    sc = Scorecard(repo=config.name or path.name, results=results)
    return sc, config


def _gate_ge(reached: str, target: str) -> bool:
    """True if `reached` gate is at or above `target` in the G1..G7 order."""
    if reached not in GATES:
        return False
    return GATES.index(reached) >= GATES.index(target)


def _on_default_branch(ctx: Context) -> bool:
    """True when HEAD is the repo's default branch (origin/HEAD if resolvable,
    else main/master by convention)."""
    code, head = ctx.git("rev-parse", "--abbrev-ref", "HEAD")
    if code != 0:
        return False  # not a git repo — nothing to protect
    branch = head.strip()
    code, origin = ctx.git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    default = origin.strip().removeprefix("origin/") if code == 0 and origin.strip() else ""
    return branch == default if default else branch in ("main", "master")


def _run_fixes(repo: Path, config: InvigilConfig, results: list, *, pr_mode: bool = False) -> bool | None:
    """Apply fixes for failing checks and stage them. Returns True if any file
    changed, False if nothing changed, or None if refused (caller exits 3).

    `pr_mode` lifts the CI-lockout for a PR-bot flow, but only on a work branch:
    the lockout's intent — no automated commits ever landing on a protected
    branch — survives, because the fixes ride a branch a human merges via PR."""
    from .fixer import apply_fixes, ci_active

    ctx = Context(repo=repo, config=config)
    if pr_mode:
        if _on_default_branch(ctx):
            print("invigil: --pr-mode refuses to fix on the default branch — switch to a work branch", file=sys.stderr)
            return None
    elif ci_active():
        print("invigil: --fix is disabled under CI (CI-lockout) — run it locally or use --pr-mode", file=sys.stderr)
        return None
    rep = apply_fixes(ctx, results)
    if rep.changed_files:
        ctx.git("add", *rep.changed_files)
    if rep.fixed:
        print(f"fixed: {', '.join(rep.fixed)}")
    if rep.unresolved:
        print(f"unresolved (fix ran, still failing): {', '.join(rep.unresolved)}", file=sys.stderr)
    if rep.changed_files:
        print(f"changed + staged: {', '.join(rep.changed_files)}")
    return rep.changed


def _wheel_candidate(path: Path) -> Path:
    """Keep exact filenames literal. A quoted glob must select exactly one file."""
    if path.is_file() or not glob.has_magic(str(path)):
        return path
    matches = list(islice((p for p in map(Path, glob.iglob(str(path))) if p.is_file()), 2))
    if len(matches) != 1:
        reason = "no files" if not matches else "multiple files"
        raise ValueError(f"wheel pattern matched {reason}. Provide exactly one .whl file.")
    return matches[0]


def _wheel_operation(value: str) -> list[str]:
    try:
        args = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError("--cmd-json requires a JSON array of strings") from exc
    if not isinstance(args, list) or not args or not all(isinstance(a, str) and "\0" not in a for a in args):
        raise ValueError("--cmd-json requires a nonempty JSON array of strings without NUL characters")
    return args


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="invigil",
        description="Verify Python wheel installation and first use outside the checkout, "
        "and check repository quality for people and agents.",
    )
    parser.add_argument("--version", action="version", version=f"invigil {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sc_cmd = sub.add_parser("score", aliases=["evaluate"], help="score a repo against the doctrine")
    sc_cmd.add_argument("path", nargs="?", default=".", help="repo path (default: .)")
    sc_cmd.add_argument("--format", choices=list(RENDERERS), default="text")
    sc_cmd.add_argument("--min-gate", default=None, help="override target gate (e.g. G4)")
    sc_cmd.add_argument("--enforce", action="store_true", help="exit non-zero if below the target gate")
    sc_cmd.add_argument("--output", help="write to FILE instead of stdout")
    sc_cmd.add_argument("--offline", action="store_true", help="skip network checks (no internet access)")
    sc_cmd.add_argument("--layer", action="append", choices=LAYERS, help="only run this layer (repeatable)")
    sc_cmd.add_argument("--group", action="append", choices=GROUPS, help="only run this group (repeatable)")
    sc_cmd.add_argument("--profile", choices=list(engine.PROFILES), help="override the .invigil.yml profile")
    sc_cmd.add_argument("--fix", action="store_true", help="apply available fixes for failing checks, then re-score")
    sc_cmd.add_argument(
        "--pr-mode", action="store_true", help="with --fix: allow fixes under CI, but only on a non-default branch"
    )
    sc_cmd.add_argument(
        "-q", "--quiet", action="store_true", help="text format only: print FAIL/WARN lines, nothing when all pass"
    )

    ck_cmd = sub.add_parser("check", help="run one check group, offline (fast — for pre-commit)")
    ck_cmd.add_argument("group", choices=GROUPS, help="the check group to run")
    ck_cmd.add_argument("path", nargs="?", default=".", help="repo path (default: .)")
    ck_cmd.add_argument("--online", action="store_true", help="allow this group's network checks to run")
    ck_cmd.add_argument("--fix", action="store_true", help="apply fixes for failing checks and stage them")
    ck_cmd.add_argument(
        "--pr-mode", action="store_true", help="with --fix: allow fixes under CI, but only on a non-default branch"
    )
    ck_cmd.add_argument(
        "-q", "--quiet", action="store_true", help="print only FAIL lines, no summary — silence means the group passes"
    )

    sub.add_parser("mcp", help='run the MCP server over stdio (needs: pip install "invigil[mcp]")')

    verify = sub.add_parser("verify", help="install a local wheel and exercise its first command")
    verify.add_argument("wheel", type=Path, help="one wheel path or quoted glob matching exactly one file")
    operation = verify.add_mutually_exclusive_group()
    operation.add_argument("--cmd", dest="operation", help="quoted command and arguments, executed without a shell")
    operation.add_argument("--cmd-json", help="first-use command as a JSON array of strings")
    verify.add_argument("--expect-contains", help="require this literal text in first-use output")
    verify.add_argument("--wheelhouse", help="install dependencies offline from this directory")
    verify.add_argument("--format", choices=list(STRANGER_RENDERERS), default="text")
    verify.add_argument("--output", type=Path, help="write the execution report to this file")

    st_cmd = sub.add_parser("stranger", help="the Cold-Start Gate: boot published artifacts and probe them (Layer 2)")
    st_cmd.add_argument("path", nargs="?", default=".", help="repo path holding .invigil.yml (default: .)")
    st_cmd.add_argument("--format", choices=list(STRANGER_RENDERERS), default="text")
    st_cmd.add_argument("--output", type=Path, help="write the execution report to this file")

    pf_cmd = sub.add_parser("portfolio", help="score several repos into one grade table (C5)")
    pf_cmd.add_argument("paths", nargs="+", help="repo paths to score")
    pf_cmd.add_argument("--update", help="replace the invigil:portfolio marker block in this file")
    pf_cmd.add_argument("--date", default=None, help="override the generated-on date (for reproducible output)")
    pf_cmd.add_argument("--badges-dir", help="write a shields.io endpoint badge <repo>.json per repo into DIR")

    args = parser.parse_args(argv)

    if getattr(args, "pr_mode", False) and not args.fix:
        parser.error("--pr-mode requires --fix")  # exit 2, argparse-style

    if args.cmd in ("score", "evaluate"):
        repo = Path(args.path).resolve()
        if not repo.exists():
            print(f"invigil: path not found: {repo}", file=sys.stderr)
            return 2
        score_kwargs = dict(
            only_layers=set(args.layer) if args.layer else None,
            only_groups=set(args.group) if args.group else None,
            offline=True if args.offline else None,
            profile=args.profile,
        )
        sc, config = score(repo, **score_kwargs)
        if args.fix:
            changed = _run_fixes(repo, config, sc.results, pr_mode=args.pr_mode)
            if changed is None:
                return 3
            sc, config = score(repo, **score_kwargs)  # re-score to reflect fixes
        if args.format == "text":
            from .report import as_text

            rendered = as_text(sc, quiet=args.quiet)
        else:
            rendered = RENDERERS[args.format](sc)
        if args.output:
            Path(args.output).write_text(rendered + "\n")
        elif rendered:
            print(rendered)

        eff = engine.resolve(config)
        target = args.min_gate or eff.fail_on or config.min_gate
        enforce = args.enforce or config.enforce or config.profile == "strict"
        if enforce and target and not _gate_ge(sc.gate_level(), target):
            print(f"invigil: gate {sc.gate_level()} is below target {target}", file=sys.stderr)
            return 1
        return 0

    if args.cmd == "check":
        repo = Path(args.path).resolve()
        if not repo.exists():
            print(f"invigil: path not found: {repo}", file=sys.stderr)
            return 2
        # A group run is offline-by-default (pre-commit speed); --online opts in.
        changed = False
        sc, config = score(repo, only_groups={args.group}, offline=not args.online)
        if args.fix and sc.failures():
            result = _run_fixes(repo, config, sc.results, pr_mode=args.pr_mode)
            if result is None:
                return 3
            changed = result
            sc, config = score(repo, only_groups={args.group}, offline=not args.online)
        fails = sc.failures()
        for r in fails:
            print(f"FAIL [{args.group}] {r.check.title}\n      why: {r.detail}\n      fix: {r.fix}")
        if not args.quiet:
            passed = sum(1 for r in sc.results if r.status == Status.PASS)
            print(f"invigil check {args.group}: {passed} passed, {len(fails)} failing")
        if fails:
            return 1
        return 1 if changed else 0  # pre-commit: files were fixed+staged, re-commit

    if args.cmd == "mcp":
        try:
            from .mcp_server import serve
        except ImportError as exc:
            if exc.name and exc.name.split(".")[0] == "mcp":
                print(
                    'invigil: the MCP server needs an optional dependency\n      fix: pip install "invigil[mcp]"',
                    file=sys.stderr,
                )
                return 3
            raise
        serve()
        return 0

    if args.cmd in ("stranger", "verify"):
        from contextlib import redirect_stdout
        from dataclasses import asdict

        import yaml

        from .stranger import StrangerError, run

        wheels = {}
        status, detail, code = "PASS", "", 0
        try:
            if args.cmd == "verify":
                from .wheel_check import verify_wheel

                artifact = {
                    "path": str(_wheel_candidate(args.wheel)),
                    "wheelhouse": args.wheelhouse,
                    "expect_contains": args.expect_contains,
                }
                if args.cmd_json is not None:
                    artifact["command"] = _wheel_operation(args.cmd_json)
                elif args.operation is not None:
                    artifact["command"] = shlex.split(args.operation)
                result = verify_wheel(
                    artifact, Path.cwd(), InvigilConfig().boot_budget_minutes * 60, discover_command=True
                )
                wheels[0] = result
                status, detail = result.status, result.detail
                code = {"PASS": 0, "FAIL": 1, "ERROR": 2}[status]
            else:
                repo = Path(args.path).resolve()
                config = InvigilConfig.load(repo)
                with redirect_stdout(sys.stderr if args.format == "json" or args.output else sys.stdout):
                    run(config, repo=repo, wheel_results=wheels)
        except (StrangerError, OSError, ValueError, yaml.YAMLError) as exc:
            status = "FAIL" if any(w.status == "FAIL" for w in wheels.values()) else "ERROR"
            detail, code = str(exc), 2 if args.cmd == "verify" else 1
        report = {
            "schema_version": 1,
            "invigil_version": __version__,
            "status": status,
            "detail": detail,
            "wheels": [{"artifact_index": i, **asdict(w)} for i, w in wheels.items()],
        }
        rendered = STRANGER_RENDERERS[args.format](report)
        if args.output:
            try:
                args.output.write_text(rendered + "\n")
            except OSError as exc:
                print(f"invigil {args.cmd}: cannot write report: {exc}", file=sys.stderr)
                return 2
        elif args.format == "json" or args.cmd == "verify":
            print(rendered)
        elif code:
            print(f"invigil stranger: {detail}", file=sys.stderr)
        return code

    if args.cmd == "portfolio":
        from datetime import date

        from .portfolio import build_table, update_block

        scorecards = []
        for p in args.paths:
            repo = Path(p).resolve()
            if not repo.exists():
                print(f"invigil: path not found: {repo}", file=sys.stderr)
                return 2
            sc, _ = score(repo)
            scorecards.append(sc)
        if args.badges_dir:
            from .report import as_ai_badge, as_badge

            bdir = Path(args.badges_dir)
            bdir.mkdir(parents=True, exist_ok=True)
            for sc in scorecards:
                (bdir / f"{sc.repo}.json").write_text(as_badge(sc) + "\n")
                (bdir / f"{sc.repo}-ai.json").write_text(as_ai_badge(sc) + "\n")
            print(f"wrote {len(scorecards) * 2} badge(s) to {bdir}")

        table = build_table(scorecards, args.date or date.today().isoformat())
        if args.update:
            target = Path(args.update)
            target.write_text(update_block(target.read_text(), table))
            print(f"updated portfolio block in {target}")
        else:
            print(table)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
