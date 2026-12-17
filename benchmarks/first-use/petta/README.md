# PeTTa installed-wheel benchmark

Both historical revisions build and install as `petta==0.1.0`. The same Python probe locates the installed package and reads `_runtime/python/helper.pl`. Plain pip and Invigil reproduced the upstream packaging failure outside the checkout. The probe covers module discovery and resource contents. Executing Prolog programs is outside its scope. [Upstream report](https://github.com/trueagi-io/PeTTa/issues/190) · [Upstream fix](https://github.com/trueagi-io/PeTTa/pull/192)

| Revision | Wheel SHA-256 | pip probe / Invigil exit | Observation |
|---|---|---|---|
| `a419959d970ec161cea6fc7b2fbc79aab0b462ec` | `437e1df2603981c8ea9eb778622a77b9b343968f676b2275a58befe024c3716f` | 1 / 1 | Missing installed petta package. [Before report](before.json) |
| `6b7f52f064bdbc82fabd0a0998404121fb01d52e` | `736d522b20f8346633c181446c20aab5df10e53232b966dd99495cd31ec13123` | 0 / 0 | Package located and nonempty helper read. [After report](after.json) |

Observed on Debian 13 x86-64 with CPython 3.12.13, pip 25.0.1, setuptools 80.9.0, wheel 0.45.1, SWI-Prolog 9.2.9 and janus-swi 1.5.3. Both reports came from Invigil commit `e919bb7`, which still reported its version as 1.8.0. Subsequent builds can produce different wheel hashes with different tooling.

## Reproduce

Use a fresh disposable Linux worker without credentials, with Python 3.12, venv, a C compiler, Python development headers, and SWI-Prolog 9.2.9 available. Run from this benchmark directory. Fetch the two archives and build the Janus wheel while online:

```sh
work=$(mktemp -d)
mkdir -p "$work/archives" "$work/results" "$work/wheels"
before=a419959d970ec161cea6fc7b2fbc79aab0b462ec
after=6b7f52f064bdbc82fabd0a0998404121fb01d52e
curl -fLsS "https://codeload.github.com/trueagi-io/PeTTa/tar.gz/$before" -o "$work/archives/before.tgz"
curl -fLsS "https://codeload.github.com/trueagi-io/PeTTa/tar.gz/$after" -o "$work/archives/after.tgz"
python -m venv "$work/tools"
. "$work/tools/bin/activate"
python -m pip install pip==25.0.1 setuptools==80.9.0 wheel==0.45.1
python -m pip wheel --wheel-dir "$work/wheels" janus-swi==1.5.3
export WHEELHOUSE="$work/wheels"
sh reproduce.sh "$work/archives" "$work/results"
```

For the Invigil comparison, install Invigil 1.9.0 into the tools environment, then repeat with `WITH_INVIGIL=1 sh reproduce.sh "$work/archives" "$work/results"`. Both wheel builds and all first-use checks can run offline after preparation. Each installation includes the real Janus dependency. A build or installation failure stops the recipe before it can count as a reproduced packaging failure.

To contribute a second result, share the OS, Python and SWI-Prolog versions, both wheel hashes and both exit codes on [Invigil #57](https://github.com/invigil/invigil/issues/57).
