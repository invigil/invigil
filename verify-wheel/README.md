# Verify a Python wheel in GitHub Actions

**1.10.0 source preview.** The dedicated Action needs a checkout containing this directory.
For a workflow you can use with PyPI today, copy the [1.9.0 CLI example](../examples/wheel-first-use.yml)
and replace `FIRST_USE_COMMAND` with a meaningful operation for your package.
The [root Action](../action.yml) continues to produce the repository scorecard.

## Add one release check

Use a disposable Linux runner with Python 3.11+ and venv support. Check out the
project with `persist-credentials: false`, grant only `contents: read` and build
the wheel once. Add this step before uploading the candidate to your release job.
Replace `REVIEWED_COMMIT_SHA` with the full commit ID of a reviewed revision
containing this Action. The v1.9.0 tag predates this directory.

```yaml
- name: Verify the candidate
  id: first_use
  uses: invigil/invigil/verify-wheel@REVIEWED_COMMIT_SHA
  with:
    wheel: dist/*.whl
    command: '["python", "-c", "import example; print(example.hello())"]'
    expect-contains: hello
```

Use your own package and expected text. For an entry-point smoke test, omit
`command` and `expect-contains`. Invigil runs the sole console script with
`--help`. If the wheel has zero or several console scripts, provide a command.
The [preview workflow](../.github/workflows/wheel-first-use-preview.yml) runs
`uses: ./verify-wheel` from an Invigil checkout.

| Input | Meaning |
|---|---|
| `wheel` | Required. Exact path or a glob matching one file. Paths are relative to the workspace unless absolute. A quoted path can contain spaces. |
| `command` | Optional JSON array of strings. No shell interpolation. The first element names Python or an installed executable. Use absolute paths for external fixtures. |
| `expect-contains` | Optional, case-sensitive literal required in the combined first-use stdout and stderr. A missing substring fails even if the command exits zero. |
| `wheelhouse` | Optional directory of candidate dependencies. Disables pip index lookup for the candidate. Installing Invigil itself can still require network access. |

The Action installs its own verifier in a temporary environment using the caller's
Python. It copies and hashes the candidate, installs it in a separate fresh
environment and runs the command from an empty directory. The default shared
verification budget is ten minutes. Allow extra job time for setup and evidence upload.

## Read the result

The job summary shows phase outcomes, exit codes and the wheel SHA-256 when
available. The step fails on a failed check or a setup error. A missing resource
can look like this even when all checkout tests pass.

| Phase | Result | Exit code |
|---|---|---|
| Environment | PASS | 0 |
| Installation | PASS | 0 |
| Inventory | PASS | 0 |
| First use | FAIL | 1 |

Use `steps.first_use.outputs.sha256` to compare the exact file before publication.
Make the publish job depend on the verification job and pass it the same wheel.
Rebuilding creates a new candidate that needs verification.

The `report` output points to the [execution JSON](../docs/cli-reference.md#invigil-verify-wheel)
in runner temporary storage. To retain it on failure, add this step. A failure
before the verifier starts can leave no report.

```yaml
- name: Save first-use evidence
  if: always() && steps.first_use.outputs.report != ''
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
  with:
    name: first-use-evidence
    path: ${{ steps.first_use.outputs.report }}
    retention-days: 7
```

Use a credential-free worker. A venv isolates dependencies but package code still
has the worker's operating-system permissions. Keep credentials out of arguments,
fixtures and output. Review the JSON before sharing it because it records the
command, dependencies and bounded process output. The Action posts no PR comments.

## How Invigil checks its own release

The [candidate workflow](../.github/workflows/release-candidate.yml) builds an sdist
and wheel on a read-only worker. It records both digests, runs the installed CLI
outside the checkout and matches the version and first-use report to that wheel.
Pull requests rehearse the transfer on another worker. The receiver checks both
files against the original job outputs and rechecks the report.

The [release workflow](../.github/workflows/release.yml) runs only on version tags.
Its publication job receives the same two verified distributions, checks the
tag and release notes, and keeps the first-use JSON outside the PyPI upload directory.
These checks cover the Python distributions. The container image has its own build.
