"""Check the installed Python package and read a bundled PeTTa resource."""

from importlib.util import find_spec
from pathlib import Path

spec = find_spec("petta")
if spec is None or spec.origin is None:
    raise SystemExit("missing installed petta package")
helper = Path(spec.origin).parent / "_runtime/python/helper.pl"
if not helper.read_bytes():
    raise SystemExit("empty helper.pl")
print("installed petta package and nonempty helper.pl found")
