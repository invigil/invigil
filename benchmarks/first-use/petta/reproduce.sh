#!/bin/sh
# Run inside a disposable POSIX worker with setuptools, wheel and a Janus wheelhouse.
set -eu
: "${WHEELHOUSE:?Set WHEELHOUSE to the absolute directory containing the janus-swi wheel}"
probe=$(realpath "$(dirname "$0")/probe.py")
archives=$(realpath "$1")
out=$(realpath "$2")
work=$(mktemp -d)
cd "$work"
export SOURCE_DATE_EPOCH=1700000000
for label in before after; do
    case "$label" in
        before) revision=a419959d970ec161cea6fc7b2fbc79aab0b462ec; expected=1 ;;
        after) revision=6b7f52f064bdbc82fabd0a0998404121fb01d52e; expected=0 ;;
    esac
    dir="$out/$label"
    mkdir -p "$dir"
    tar -xzf "$archives/$label.tgz" "PeTTa-$revision"
    python -m pip wheel --no-deps --no-index --no-build-isolation -w "$dir" "./PeTTa-$revision"
    wheel="$dir/petta-0.1.0-py3-none-any.whl"
    sha256sum "$wheel"
    python -m venv "$label-env"
    "$label-env/bin/pip" install --no-index --find-links "$WHEELHOUSE" "$wheel"
    rc=0
    "$label-env/bin/python" -I "$probe" > "$dir/pip.txt" 2>&1 || rc=$?
    cat "$dir/pip.txt"
    test "$rc" -eq "$expected"
    if [ "${WITH_INVIGIL:-0}" = 1 ]; then
        rc=0
        python -m invigil.cli verify "$wheel" --wheelhouse "$WHEELHOUSE" \
            --cmd "python -I '$probe'" --format json --output "$dir/report.json" || rc=$?
        test "$rc" -eq "$expected"
        python - "$dir/report.json" "$expected" <<'PY'
import json, sys
report = json.load(open(sys.argv[1]))["wheels"][0]
assert report["phase"] == "first-use"
assert report["status"] == ("FAIL" if sys.argv[2] == "1" else "PASS")
print(report["sha256"], report["output"].strip())
PY
    fi
done
