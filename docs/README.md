# Invigil documentation

The [README](../README.md) is the landing page. Deep docs live here.

## Index

- [Verify one Python wheel](cli-reference.md#invigil-verify-wheel) · [Try the demo](../examples/first-use-demo/README.md)
- [Use the released CLI in GitHub Actions](../examples/wheel-first-use.yml) · [Dedicated Action preview](../verify-wheel/README.md)
- [Configured Cold-Start Gate and JSON reports](cli-reference.md#invigil-stranger-path)
- [Optional scorecard profiles](cli-reference.md#profile-presets)
- [The doctrine and the Gates](doctrine.md) — what G1–G7 mean, why every FAIL carries a
  fix, and how to bend the doctrine with `.invigil.yml` instead of forking it.
- [CLI reference](cli-reference.md) — every command, flag, and exit code.
- [MCP tool API](cli-reference.md#invigil-mcp) — arguments, results and an example call.
- [Stability](stability.md) — what Alpha actually means: which surfaces are safe to build
  automation on, which are expected to move, and the conditions for Beta.
- [Good first issues](good-first-issues.md) — how the GFI pool is shaped, and how to
  pick one up.
- [How often Invigil is wrong](false-positives.md) — the false-positive audit: method,
  per-check error rate, what was fixed, and what is still unaudited.
- [Build log](log/README.md) — the August 2026 audit, project decisions and historical metrics.

For the `.invigil.yml` field reference the authoritative source is the
[JSON schema](../schema/invigil.schema.json) plus the [examples](../examples/).
Conventions for AI coding agents live in [AGENTS.md](../AGENTS.md).
