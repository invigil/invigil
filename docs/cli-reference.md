# Invigil CLI Reference

Full reference for every `invigil` subcommand, flag, and exit code.

---

## Installation

```bash
# PyPI
pip install invigil

# Docker
docker run --rm -v $(pwd):/repo ghcr.io/invigil/invigil:latest score /repo

# pre-commit (add to .pre-commit-config.yaml)
repos:
  - repo: https://github.com/invigil/invigil
    rev: v1
    hooks:
      - id: invigil-layout
      - id: invigil-secrets
```

---

## Exit codes (all subcommands)

| Code | Meaning |
|---|---|
| `0` | Success / gate satisfied (or report-only mode) |
| `1` | Enforcement active and gate is below target; or `invigil check` found failures; or `--fix` staged changes (pre-commit signal); or an artifact failed verification |
| `2` | Usage error, path not found, or report output could not be written |
| `3` | A fix operation was refused, or `invigil mcp` needs its optional dependency |

---

## `invigil score [PATH]`

The optional scorecard reports repository checks and suggested fixes. `invigil evaluate`
is an alias for `invigil score`. By default the scorecard reports results. The `strict`
profile, `--enforce` or `project.enforce: true` activates enforcement. See
[profile presets](#profile-presets) for thresholds.

`--fix` applies available mechanical fixes (refused under CI: exit 3). `--fix --pr-mode` lifts that CI-lockout for PR-bot flows, but refuses (exit 3) on the repo's default branch — automated fixes may only land on a work branch that a human merges via PR. The same flags exist on `invigil check`.

`-q`/`--quiet` (text format, also on `invigil check`): print only FAIL/WARN lines with their fixes — no header, no summary. A fully passing run produces no output: silence is the pass signal, so it composes cleanly in scripts and pre-commit hooks.

```bash
invigil score .
invigil score /path/to/repo --format markdown --output score.md
invigil score . --enforce --min-gate G3
invigil score . --offline --profile light
invigil score . --fix   # apply mechanical fixes for failing checks
```

### Options

| Flag | Default | Description |
|---|---|---|
| `PATH` | `.` | Path to the repo root |
| `--format` | `text` | Choose `text`, `json`, `markdown`, `badge`, `ai-badge` or `llm` |
| `--min-gate` | profile default | Hard-fail below this gate (e.g. `G3`) |
| `--enforce` | off | Exit 1 if gate is below target |
| `--output FILE` | stdout | Write output to FILE instead of stdout |
| `--offline` | off | Skip all network checks (scorecard.dev, GitHub API) |
| `--layer LAYER` | all | Only run checks on this layer: `local`, `network`, `heavy` |
| `--group GROUP` | all | Only run checks in this group: `layout`, `secrets`, `errors`, `supply-chain`, `evidence`, `doors`, `ai` |
| `--profile` | config | Choose `audit`, `light`, `progressive` or `strict` |
| `--fix` | off | Apply safe mechanical fixes for failing checks; stages changed files |

### Output formats

**`text`** — human-readable terminal output with failures sorted by effort:
```
Invigil scorecard — my-repo
  Gate: G3   Grade: B+   Score: 24/29 (83%)

Failing checks (fix these to raise the gate):
  [G5] docs/ has an index  [minutes]
        why: no docs index
        fix: add docs/README.md linking every deep doc
```

**`json`** — machine-readable, suitable for dashboards and CI parsers.

**`markdown`** — GitHub PR comment format with a failures table.

**`badge`** — shields.io endpoint JSON:
```json
{
  "schemaVersion": 1,
  "label": "invigil",
  "message": "G3 · B+ · artifact verified daily",
  "color": "green",
  "cacheSeconds": 3600
}
```

Use with:
```markdown
![invigil](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/ORG/REPO/main/badges/REPO.json)
```

---

## `invigil check GROUP [PATH]`

Run one check group offline — fast (\<200ms), designed for pre-commit hooks.
Exits 1 if any check in the group fails.

```bash
invigil check layout .
invigil check secrets .
invigil check supply-chain . --online   # allow network checks in this group
invigil check layout . --fix            # auto-fix and stage
```

### Available groups

| Group | Checks | Layer |
|---|---|---|
| `layout` | README, LICENSE, quickstart, .env.example | local |
| `secrets` | tracked secret files, gitleaks history scan | local |
| `errors` | deep-health endpoint, correlation id, error tests | local |
| `supply-chain` | smoke-published, dependabot, SHA-pinned, lockfile, coverage, matrix | local |
| `evidence` | Scorecard workflow, score, signed releases, SECURITY, CHANGELOG | local + network |
| `doors` | docs index, CONTRIBUTING, CoC, CLI reference, good-first-issues | local + network |
| `ai` | llms.txt/AGENTS.md, no secrets in AI docs, agent scope visibility | local |

### Options

| Flag | Default | Description |
|---|---|---|
| `GROUP` | required | Check group to run (see table above) |
| `PATH` | `.` | Path to the repo root |
| `--online` | off | Allow network checks in this group (default: offline-only) |
| `--fix` | off | Apply fixes and stage; exits 1 as pre-commit signal to re-commit |

---

## `invigil mcp`

Install `invigil[mcp]==1.9.0` and configure the client to launch `invigil mcp`
over stdio. Version 1.9.0 supports MCP SDK 1.30 through 1.x and SDK 2.x. Use a
trusted checkout and pass an absolute repository path on the server's machine.
Relative paths resolve from the server's working directory.

| Tool | Arguments | Result in the MCP text content |
|---|---|---|
| `evaluate_repo` | Required `path` (string). Optional `format` defaults to `"llm"` and also accepts `"json"`. Optional `offline` defaults to `true`. | A compact repository scorecard with findings and fixes, or the scorecard serialized as JSON text. |
| `check_group` | Required `path` and `group` (strings). See [available groups](#available-groups). | A compact scorecard for the selected group, evaluated offline. |
| `preview_fixes` | Required `path` (string). | A JSON string with `fixable_checks`, `no_fix_available`, `would_change_files`, and `mutations`. The built-in fixer runs in dry-run mode. |

For example, pass these parameters to the client's MCP `tools/call` method
after substituting the absolute path to your repository:

```json
{"name": "check_group", "arguments": {"path": "/work/my-project", "group": "ai"}}
```

A missing path, invalid group, or unsupported format produces a tool error.
A successful call can return a scorecard with failing checks. To verify an
installed wheel and save its execution report, use [`invigil verify`](#invigil-verify-wheel).

---

## `invigil stranger [PATH]`

Run the **Cold-Start Gate** for the artifacts and probes declared in `.invigil.yml`.
The command retains the name `stranger` for compatibility, as does the
[reusable workflow](../.github/workflows/stranger-gate.yml). For one local wheel,
[`invigil verify`](#invigil-verify-wheel) works without configuration.

```bash
invigil stranger .
invigil stranger /path/to/repo
```

Verify a local Python wheel before publishing (initially tested on Linux):

```yaml
artifacts:
  - type: wheel
    path: dist/example-0.1.0-py3-none-any.whl
    command: [python, -c, "import example; print(example.hello())"]
    expect_contains: "hello"
boot_budget_minutes: 2
```

Build the wheel with your project's existing build command first. `path` names
one wheel relative to the configuration directory; glob patterns are rejected.
The wheel is copied and hashed, installed into a fresh temporary venv, and tested
from an empty working directory. `command` is an argv list, not shell text;
its executable must be `python` or a script installed in that venv. Every wheel
requires a first-use command. Exit zero is required, plus `expect_contains` when
provided. `--version` alone only verifies that invocation, not the application's
main operation.

Each wheel has one `boot_budget_minutes` budget covering environment creation,
installation and first use. The environment is removed afterward. The report
includes the wheel SHA-256, the failing phase, and bounded diagnostic output.
`FAIL` means the declared operation failed; `ERROR` means configuration, setup,
installation or execution could not complete. Both produce CLI exit code 1.
An install error alone does not establish a defective application.

Dependencies normally resolve through pip's default index; host pip configuration,
Python paths and environment variables are not inherited. For offline runs, set
`wheelhouse: path/to/wheels` to a directory containing the required dependencies
(relative to the configuration directory). This disables indexes. Artifact `env`
values are explicitly passed to first use, with isolation settings protected.
Do not put credentials in the configuration. Explicit values are redacted from
captured output, but arbitrary application output is not guaranteed secret-free.

A venv isolates Python dependencies, **not untrusted code**. Use a disposable CI
worker/container without credentials for unfamiliar artifacts. The runner does
not publish, automatically execute README instructions, or claim release safety.
Existing PyPI/container artifact behavior is unchanged. To save machine-readable evidence:

```bash
invigil stranger . --format json --output first-use.json
```

Without `--output`, JSON is written to stdout; progress goes to stderr. Reports
are saved on verification failures too. Exit codes remain 0 for success, 1 for
verification/setup failure, and 2 if the report cannot be written or arguments
are invalid. The output directory must already exist.

Execution JSON uses `schema_version: 1`, separate from scorecard JSON. It includes
an overall status/detail and a `wheels` list with configuration artifact indexes,
SHA-256, command, Python/platform, installed dependency names/versions, elapsed
time and per-phase results. Phases are environment, installation, inventory and
first-use; each has status, return code (nullable), elapsed time and bounded
combined stdout/stderr. Dependencies are observed versions, not a lockfile or a
security attestation. A failed earlier artifact leaves later wheels `NOT_RUN`.
For legacy PyPI/container artifacts, the overall outcome is reported but detailed
execution remains in stderr. The runner stops at the first failure.

The configuration above works with Invigil 1.8.0 or later. The
[copyable wheel workflow](../examples/wheel-first-use.yml) uses the direct
1.9.0 CLI. Set `FIRST_USE_COMMAND` to an operation that checks your package's output.
The workflow builds one candidate, verifies it, and saves evidence even on failure;
it never publishes. It uses GitHub-hosted Linux workers with read-only repository
permissions and no persisted checkout credentials. Do not add deployment secrets
to this job. Network installation resolves dependencies at run time; use a local
wheelhouse for controlled offline dependency resolution.

Artifact retention follows [GitHub's upload-artifact action](https://github.com/actions/upload-artifact);
the example retains the report and candidate wheel for seven days.

`.invigil.yml` artifact declaration:
```yaml
artifacts:
  - type: pypi
    name: my-package
  - type: ghcr
    image: ghcr.io/org/image:latest
    command: ["--version"]
    expect_contains: "my-package"

probes:
  - url: http://localhost:8080/health
    expect_status: 200
    expect_contains: "ok"

boot_budget_minutes: 10
```

---

## `invigil portfolio PATHS...`

Score multiple repos and emit a portfolio grade table. Used by the scheduled `portfolio.yml` workflow to keep the grade table current without hand-typing.

```bash
invigil portfolio . ../other-repo --update PORTFOLIO.md
invigil portfolio . ../repo-a ../repo-b --badges-dir badges/
```

### Options

| Flag | Default | Description |
|---|---|---|
| `PATHS` | required | One or more repo paths to score |
| `--update FILE` | stdout | Replace the `invigil:portfolio` marker block in FILE |
| `--badges-dir DIR` | — | Write `<repo>.json` shields.io badge files to DIR |
| `--date DATE` | today | Override the generated-on date (for reproducible output) |

---

## `.invigil.yml` configuration

```yaml
version: 1

project:
  name: my-repo           # display name in reports (default: directory name)
  language: python        # python | node | go | multi
  min_gate: G3            # fallback when no profile or override sets a target
  enforce: false          # enable to fail below the effective target

profile: progressive      # audit | light | progressive | strict

checks:
  disable:
    - deep-health                 # omit if the project has no service
  optional:
    - readme-length               # make optional
  weights:
    license-apache2: 3            # make this check count more
    good-first-issues: 0          # report without affecting the letter grade
  thresholds:
    fail_on: G3                   # fail below G3 when enforcement is enabled

# Layer 2 — Cold-Start Gate
artifacts:
  - type: pypi
    name: my-package
  - type: ghcr
    image: ghcr.io/org/image:latest
    command: ["--version"]
    expect_contains: "my-package"

probes:
  - url: http://localhost:8080/health
    expect_status: 200

boot_budget_minutes: 10
```

### Profile presets

These profiles set scoring policy. Select one with `invigil score . --profile audit`
or the top-level `profile` field. They have no effect on `invigil verify`.

| Profile | Scope | Default behavior |
|---|---|---|
| `audit` | All layers | Report. Gives zero weight to selected conventions such as good-first-issue counts. Makes README length, deep health and error correlation optional. |
| `light` | Local, offline | Report. Makes all checks non-mandatory. |
| `progressive` | All layers | Default. Report with a G3 target when enforcement is enabled. |
| `strict` | All layers | Enforce G4. |

Use `--offline` to skip network checks. The CLI can override the profile, while
repository-specific check overrides still apply. Optional checks can affect the
letter grade. A failed blocker still clears the gate level. Use `checks.disable`
to skip checks entirely, as in the [library example](../README.md#choose-a-scorecard-profile).

When enforcement is active, Invigil uses the first available target from
`--min-gate`, `checks.thresholds.fail_on`, the profile target, then `project.min_gate`
(default G4). Both `audit` and `light` use that fallback unless a target is set.
A gate level below the target exits 1. Meeting the target passes.

---

## Project plugin API (`.invigil/plugins/`)

Drop a `.py` file in `.invigil/plugins/` to add custom checks. No imports from Invigil required — just define `invigil_register_check()`:

```python
# .invigil/plugins/my_check.py

def invigil_register_check() -> list[dict]:
    return [{
        "id":             "my-check",          # unique, kebab-case
        "gate":           "G2",                # G1..G7
        "title":          "My custom rule",
        "weight":         1,
        "mandatory":      False,               # True = gate failure; False = advisory ding
        "layer":          "local",             # local | network | heavy
        "group":          "layout",            # any existing group name
        "effort":         "minutes",           # minutes | hours | days
        "check_callback": run_check,
        "fix_callback":   None,                # optional
    }]


def run_check(ctx):
    from invigil.model import Check, CheckResult, Status
    check = Check(id="my-check", gate="G2", title="My custom rule")
    if (ctx.repo / "MY_REQUIRED_FILE.md").exists():
        return CheckResult(check, Status.PASS, "found")
    return CheckResult(check, Status.FAIL, "missing", "add MY_REQUIRED_FILE.md")
```

Invigil discovers all `*.py` files in `.invigil/plugins/` automatically. A plugin that fails to import or returns an invalid manifest emits a `WARN` result and never crashes the scorecard.

## `invigil verify WHEEL`

On a POSIX worker, install one local wheel into a fresh environment and run its
sole console script with `--help`. For a library, a wheel with several scripts,
or a deeper first-use check, supply a quoted command. Arguments are passed
directly to the executable. The working directory starts empty, so supply
absolute paths to external fixtures.

```bash
invigil verify dist/*.whl
invigil verify dist/*.whl --cmd "bakex scan --results /tmp/sample-xccdf.xml --json" --format json
```

Use a glob matching exactly one wheel. Use `--wheelhouse DIR` for an offline
install and `--output FILE` to save evidence. Exit codes are 0 for success,
1 for a failed first-use check, and 2 for configuration or execution errors.
Use a disposable, credential-free worker for third-party artifacts.

### Structured first use in the source preview

The [wheel Action](../verify-wheel/README.md) uses these additions to the same
verifier. They require a checkout newer than the 1.9.0 release.

```bash
invigil verify 'dist/*.whl' --cmd-json '["mytool", "inspect", "two words"]' \
  --expect-contains 'ready' --format json --output first-use.json
```

Replace the executable and expected text with your own. Use either `--cmd` or
`--cmd-json`. The JSON form takes a nonempty string array and preserves argument
boundaries without a shell. A quoted glob must match exactly one file. The
verifier records a configuration error for zero or multiple matches. An exact
existing filename takes priority over glob expansion. A missing case-sensitive
substring in combined stdout and stderr fails first use even on exit zero.
The JSON report records the actual exit code and the failed phase.
