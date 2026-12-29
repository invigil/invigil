# Invigil

**Verify what you ship.** Invigil installs your Python wheel in a fresh environment
and runs a command outside the source checkout. It records the wheel’s SHA-256,
the installed dependencies and the result of each step.

In the [first-use demo](#try-the-first-use-demo), the source tree contains a file the wheel left out.

```text
SOURCE CHECK: PASS — Hello from the installed wheel!

BROKEN WHEEL:
  environment: PASS
  installation: PASS
  inventory: PASS
  first-use: FAIL
```

The installed command raised `FileNotFoundError`. Including `greeting.txt` in the wheel
made the same command pass. [See a real packaging failure reproduced with PeTTa](benchmarks/first-use/petta/README.md).

[![CI](https://github.com/invigil/invigil/actions/workflows/ci.yml/badge.svg)](https://github.com/invigil/invigil/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![PyPI](https://img.shields.io/pypi/v/invigil)](https://pypi.org/project/invigil/)
[![GitHub Marketplace](https://img.shields.io/badge/Marketplace-Invigil-2088FF?logo=githubactions&logoColor=white)](https://github.com/marketplace/actions/invigil-product-quality-gate)
[![Docker](https://img.shields.io/badge/ghcr-invigil%2Finvigil-2496ed?logo=docker&logoColor=white)](https://github.com/invigil/invigil/pkgs/container/invigil)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/invigil/invigil/badge)](https://scorecard.dev/viewer/?uri=github.com/invigil/invigil)
[![Invigil grade](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/invigil/invigil/main/badges/invigil.json)](https://github.com/invigil/invigil)
[![AI-ready](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/invigil/invigil/main/badges/invigil-ai.json)](https://github.com/invigil/invigil#when-your-user-is-an-agent)

## Quick Start

### Verify your wheel

Build one wheel in `dist/`. On a POSIX worker with Python 3.11+ and venv support,
run the following from your project. No `.invigil.yml` or scorecard is required.

```bash
python3 -m venv .venv-invigil
.venv-invigil/bin/python -m pip install invigil==1.9.0
.venv-invigil/bin/invigil verify dist/*.whl
```

With exactly one console script, Invigil runs it with `--help`. To catch missing data files,
choose a command that actually reads them. For a library or multiple scripts, supply
`--cmd` explicitly. Replace `example` and the assertion with your package’s first operation.

```bash
.venv-invigil/bin/invigil verify dist/*.whl \
  --cmd "python -c \"import example; assert example.hello() == 'hello'\"" \
  --format json --output first-use.json
```

Exit `0` means the chosen operation passed, `1` means first use failed and `2` means a setup or usage error.
[CLI reference](docs/cli-reference.md#invigil-verify-wheel)

Use disposable workers without credentials. A venv isolates dependencies, but package code
runs with the worker’s permissions. Review command arguments and output before sharing reports.

### GitHub Actions

[Copy the workflow for Invigil 1.9.0](examples/wheel-first-use.yml) into `.github/workflows/`
and set `FIRST_USE_COMMAND`. It builds one candidate, verifies it and saves the wheel and
JSON even on verification failure. Publish the same verified wheel to avoid testing a different build.

The [dedicated wheel Action](verify-wheel/README.md) is a source preview. It adds a job summary
and a SHA-256 output. The root Marketplace Action runs the [optional scorecard](#optional-repository-scorecard).

## Try the first-use demo

On Linux with Python 3.11+ and venv support, run the two wheel fixtures:

```bash
git clone --branch v1.9.0 https://github.com/invigil/invigil.git
cd invigil
python3 -m venv .venv
.venv/bin/python -m pip install invigil==1.9.0
.venv/bin/python examples/first-use-demo/run.py
```

The demo exits successfully when the broken wheel fails and the repaired wheel passes.
It saves both JSON reports. [Demo details](examples/first-use-demo/README.md) ·
[Share a first-run result](https://github.com/invigil/invigil/issues/new?template=first_run.yml) ·
[Join the maintainer pilot](https://github.com/invigil/invigil/issues/70)

## Why

A clean-install smoke script can catch the same defect. Invigil gives each run the same
report structure so a reviewer can match a failure to the exact artifact. A passing result
covers only the command, dependencies and environment exercised.

## How Invigil fits in your stack

| When | Command | Evidence |
|---|---|---|
| Before publishing a wheel | [`invigil verify`](#verify-your-wheel) | Installation and first use of the candidate |
| After publishing a package or image | [`invigil stranger`](#how-it-works) | Configured Cold-Start Gate operations and probes |
| Reviewing a repository | [`invigil score`](#optional-repository-scorecard) | Optional static checks, grade and suggested fixes |

## Install

Start with PyPI or the GitHub Actions workflow. Docker, pre-commit and MCP are optional.

| Channel | Use | Entry point |
|---|---|---|
| [PyPI](https://pypi.org/project/invigil/) | Verification and scoring | `pip install invigil==1.9.0` |
| [GitHub Actions](#github-actions) | Wheel verification | [CLI workflow](examples/wheel-first-use.yml) |
| [Marketplace](#optional-repository-scorecard) | Repository scorecard | [Root Action](action.yml) |
| Docker | Score a mounted checkout | `docker run --rm -v "$PWD:/repo" ghcr.io/invigil/invigil score /repo` |
| [pre-commit](#lightweight--modular) | Local checks | `invigil-layout`, `invigil-secrets` |
| [MCP server](#mcp-server) | Agent-assisted repository checks | `pip install "invigil[mcp]==1.9.0"` then `invigil mcp` |

Release artifacts include cosign signatures for the wheel, sdist and container image,
and an SPDX SBOM. See the [release workflow](.github/workflows/release.yml).

## How it works

The **Cold-Start Gate** runs the checks declared in `.invigil.yml` through
`invigil stranger .`. The command and reusable workflow retain their original names
for existing callers. Use this path for scheduled checks of published packages, CLI
images and HTTP services, or to [configure a local wheel](docs/cli-reference.md#invigil-stranger-path).

```yaml
# .github/workflows/stranger-gate.yml
name: Cold-Start Gate
on:
  schedule: [{ cron: "0 3 * * *" }]
  workflow_dispatch:
permissions:
  contents: read
jobs:
  stranger:
    uses: invigil/invigil/.github/workflows/stranger-gate.yml@b7a3bf87e905f1bbaf1802d16e45d76ed662d58d  # v1.9.0
    with:
      invigil-ref: invigil==1.9.0
```

## Optional repository scorecard

Use this separately to review onboarding, documentation and repository conventions.
The [seven gates](docs/doctrine.md) describe the scoring policy. A grade alone gives
no evidence that a package installed or ran.

```bash
invigil score . --profile audit --offline
invigil score . --format markdown
invigil score . --format json
```

For a read-only CI job, use the root Action and put the scorecard in the job summary.
Pin Actions by commit so a tag move cannot change the code that runs.

```yaml
# .github/workflows/quality-gate.yml
name: Repository scorecard
on: [pull_request]
permissions:
  contents: read
jobs:
  invigil:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
        with:
          persist-credentials: false
      - uses: invigil/invigil@b7a3bf87e905f1bbaf1802d16e45d76ed662d58d  # v1.9.0
        id: invigil
        with:
          comment: "false"
          enforce: "false"
      - run: cat "${{ steps.invigil.outputs.report }}" >> "$GITHUB_STEP_SUMMARY"
```

The Action also exposes `badge` and `ai-badge` JSON paths. The default profile
reports findings without blocking. A repository using `strict` or `project.enforce: true`
can still fail the scoring step even with `enforce: "false"`.

### Fix by PR

The optional [fix workflow](.github/workflows/fix-pr.yml) applies mechanical fixes
on a work branch and opens one batched PR. It uses `invigil score --fix --pr-mode`;
protected-branch safeguards remain in place. Closing its PR without merging is
respected until the work branch is deleted. See the
[CLI reference](docs/cli-reference.md) for configuration and limits.

## Configuration

**Wheel verification** uses command-line arguments. **The scorecard** optionally reads
`.invigil.yml`. **The Cold-Start Gate** reads its artifacts and probes from that file.

### Choose a scorecard profile

| Profile | When to use it |
|---|---|
| `audit` | Reviewing another project. Good-first-issue counts carry zero weight. README length and deep-health checks become optional but can still affect the grade. |
| `light` | Local, offline checks with mandatory requirements relaxed. |
| `progressive` | Default. Report first and optionally enforce G3. |
| `strict` | Enforce G4 by default. |

Profiles control scoring policy. Invigil skips deep health and error correlation
when it detects no HTTP service. The development version distinguishes an
`aiohttp.ClientSession` client from an `aiohttp.web` server. If 1.9.0 flags a
client-only project, disable those two checks in `.invigil.yml`.

```yaml
version: 1
profile: audit
checks:
  disable: [deep-health, error-correlation-id]
```

See [profile settings](docs/cli-reference.md#profile-presets) for overrides and enforcement.

### Configure the Cold-Start Gate

Declare artifacts and probes in `.invigil.yml`, then run `invigil stranger .`.
See the [wheel example](docs/cli-reference.md#invigil-stranger-path),
[service example](examples/python-app.invigil.yml) and [schema](schema/invigil.schema.json).

## Lightweight & modular

For pre-commit, run local checks such as `invigil check layout` without a network connection.

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/invigil/invigil
    rev: v1.9.0
    hooks: [{ id: invigil-layout }, { id: invigil-secrets }]
```

Use `invigil score . --offline` to skip network checks or `--group supply-chain`
to focus on one area. The [scoring guide](docs/doctrine.md) explains how skips affect the grade.

## When your user is an agent

The `ai` group checks documentation structure and other signals. It does not execute
the commands in agent instructions. Use `invigil verify WHEEL --cmd COMMAND` to exercise a chosen operation.

| Check | What Invigil looks for |
|---|---|
| `agents-md-actionable` | Your `AGENTS.md`/`CLAUDE.md` contains a code fence and an action keyword |
| `llms-txt-shape` | `llms.txt` is spec-shaped and fits a 10 KB context budget |
| `agent-context-fresh` | Agent instructions aren't 90+ days staler than the source they describe |
| `readme-heading-hierarchy` | The README chunks cleanly (one H1, real H2 sections) |
| `exit-codes-documented` | A CLI's exit codes are enumerated — agents branch on codes, not prose |
| `llms-no-secrets` | Known credential patterns in machine-readable files |
| `agent-scope-visibility` | Agent code declares its tool inventory (blast-radius precondition) |

Use `invigil score . --format llm` for a compact report. To generate an AI-ready badge, run

```bash
invigil score . --format ai-badge --output badges/ai-ready.json   # commit this
```

```markdown
![AI-ready](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/OWNER/REPO/main/badges/ai-ready.json)
```

In CI the Action emits it for you — `steps.<id>.outputs.ai-badge` is the path to the same JSON.

### MCP server

An editor agent can check a trusted checkout before a pull request. Start with
`evaluate_repo`, preview proposed edits with `preview_fixes`, then call
`check_group` after an edit to see the updated findings.

Install with `pip install "invigil[mcp]==1.9.0"` and launch `invigil mcp` over stdio.
Clients using `mcpServers` can launch the same version with `uvx`:

```json
{ "mcpServers": { "invigil": { "command": "uvx", "args": ["--from", "invigil[mcp]==1.9.0", "invigil", "mcp"] } } }
```

The registry identifier is `mcp-name: io.github.invigil/invigil`.
See the [MCP tool reference](docs/cli-reference.md#invigil-mcp) for arguments,
defaults, results, and an example call.

## The doctrine

See the [scoring policy](docs/doctrine.md) and [known limitations](docs/false-positives.md).

## Stability

Invigil is **Alpha**. See [the stability policy](docs/stability.md) before automating
against exit codes, JSON reports or badges. Scorecards include a `doctrine_version`
so you can identify changes to the scoring rules.

## Contributing

Issues and PRs welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and
[good first issues](https://github.com/invigil/invigil/labels/good%20first%20issue). Invigil
grades itself in CI; self-score is currently report-only. See the scoped
[beginner tasks](https://github.com/invigil/invigil/issues?q=is%3Aopen+label%3A%22good+first+issue%22)
and [benchmark tasks](https://github.com/invigil/invigil/issues?q=is%3Aopen+label%3A%22help+wanted%22).

## License

Apache-2.0 — see [LICENSE](LICENSE).
