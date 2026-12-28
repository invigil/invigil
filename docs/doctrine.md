# The doctrine

Invigil encodes a specific product-quality doctrine — the **Silent User Doctrine** and its
Five Disciplines. The premise:

> Absence of complaints is not absence of problems. Silence is the loudest negative signal
> a project gets.

Users who bounce don't file issues. They close the tab. You tested at release time; they
arrive months later, after dependencies drifted, registries changed, and the install path
you verified once quietly stopped working. Only automation is awake then. Invigil is that
automation.

## The Gates

The optional [repository scorecard](../README.md#optional-repository-scorecard) covers
onboarding (G1), actionable errors (G2), artifact checks (G3), supply-chain evidence (G4)
and audience documentation (G5). External contribution (G6) and independent adoption
(G7) need evidence from people outside the project.

The gate level tracks consecutive gates whose mandatory checks have no failures.
A failed blocker clears the gate level. The letter grade uses the weighted share
of passing checks, excluding skips. An A grade can coexist with a failed gate.
Use [wheel verification](cli-reference.md#invigil-verify-wheel) for execution evidence.

## Why every FAIL carries a fix

A gate that can't tell you how to pass it is the same broken-error-message anti-pattern
it exists to catch. So every check returns *what's wrong, why it matters, and the exact
command or edit that fixes it* — enforced in the check model itself
([`src/invigil/model.py`](../src/invigil/model.py)); a `FAIL` without a `fix` is a bug.

## Bending it without forking it

Start with a [profile](cli-reference.md#profile-presets) in `.invigil.yml`.
Use `audit` for third-party reviews, `light` for local checks, `progressive` for the
default report or `strict` for enforcement. Apply overrides under `checks`.

- `disable` lists checks that should report SKIP.
- `optional` lists checks that can affect the grade without being mandatory.
- `weights` changes the contribution to the letter grade. Zero weight alone leaves mandatory status unchanged.
- `thresholds.fail_on` sets the target used when enforcement is enabled.

See the [configuration example](../README.md#choose-a-scorecard-profile) and
[JSON schema](../schema/invigil.schema.json).

## Resilient by design

A check that crashes the build teaches people to remove the check. Two rules follow:

- **Network failures SKIP, never FAIL.** A scorecard.dev timeout is excluded from the
  grade entirely — never a false A-to-C downgrade, never a red build for someone else's
  outage.
- **A crashing check becomes a WARN.** The registry wraps exceptions, so a bug in one
  check can't take down the run.

Checks are tagged `local` / `network` / `heavy`, so you can slice the run to fit where
it's running: `--offline`, `--layer local`, `--group supply-chain`. The filesystem checks
finish in ~120ms, which is what makes the pre-commit hooks usable.

## AI-era native

The [AI check group](../README.md#when-your-user-is-an-agent) examines the structure
and content of agent instructions. A passing result does not prove that a documented
command runs successfully.

The `agent-scope-visibility` check is the first slice of a harder question the ecosystem
hasn't answered yet: *what's the blast radius if this agent is prompt-injected?* Agent
code that declares its tool inventory can at least be reasoned about.
