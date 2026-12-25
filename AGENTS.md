# AGENTS.md — conventions for AI coding agents

Invigil is a Python 3.11+ package (src layout). Use `invigil verify` for a single
wheel and `invigil stranger` for the configured Cold-Start Gate. The optional
`invigil score` command checks a repository without verifying the artifact.

## Build / test / lint

```bash
uv sync --locked --extra mcp
uv run ruff check . && uv run ruff format --check .        # lint + format gate
uv run --no-sync pytest --cov=invigil --cov-fail-under=80     # tests + coverage floor
uv run --no-sync invigil evaluate . --format llm              # dogfood: grade Invigil with Invigil, before every PR
```

## Layout

- `src/invigil/model.py` — Check / CheckResult / Scorecard, scoring + gate logic.
- `src/invigil/context.py` — repo/git/gh/workflow helpers handed to every check.
- `src/invigil/checks/gN_*.py` — checks grouped by Gate; each `@register(...)`-ed.
- `src/invigil/report.py` — text/json/markdown/badge/ai-badge/llm renderers (`RENDERERS`
  is the single source for `--format` choices; adding a key adds the flag).
- `src/invigil/cli.py` — CLI entry point for verification, scoring and other commands.

## Conventions (do these or CI/self-score will reject the change)

- Every check is `(Context) -> CheckResult`. **A FAIL must set `fix`** (the exact
  command/edit to pass). Read its own metadata via `fn.__invigil__`.
- Prefer `Status.SKIP` over `FAIL` when a check doesn't apply to the repo's shape
  (e.g. a web-only check on a CLI). Grade honestly.
- Never let a check crash the run; the registry wraps exceptions into WARN.
- Keep checks dependency-light: git/gh via subprocess, no new runtime deps beyond
  PyYAML without discussion.

## Wheel verification

The root Action grades repositories. The [wheel Action preview](verify-wheel/README.md)
has a separate entry point in `verify-wheel/action.yml`. Run
`uv run --no-sync pytest tests/test_verify_action.py tests/test_wheel_check.py`
for its command, report and wheel regressions. The [CLI workflow](examples/wheel-first-use.yml)
uses released 1.9.0 features. Keep unreleased input names out of that workflow.

## First-run feedback

Run the README first-use demo. Both wheels install and only the repaired one completes first use. When asked to test, record the exact version, OS, command, exit code and observed result. Mark skipped steps explicitly. Draft a short, sanitized report for the operator. Publish only with explicit permission, and check for duplicates first. [Feedback form](https://github.com/invigil/invigil/issues/new?template=first_run.yml)
