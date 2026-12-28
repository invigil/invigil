"""Bind the release archives to the first-use report and independent build job outputs."""

import argparse
import hashlib
import json
import re
import tomllib
from pathlib import Path


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def distributions(directory: Path, version: str) -> tuple[Path, Path]:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Expected a stable release version")
    wheel = directory / f"invigil-{version}-py3-none-any.whl"
    source = directory / f"invigil-{version}.tar.gz"
    if directory.is_symlink() or set(directory.iterdir()) != {wheel, source}:
        raise ValueError("Expected exactly the versioned wheel and sdist")
    if any(p.is_symlink() or not p.is_file() or not p.stat().st_size for p in (wheel, source)):
        raise ValueError("Expected nonempty regular distribution files")
    return wheel, source


def verify(directory: Path, version: str, wheel_sha: str, source_sha: str) -> None:
    wheel, source = distributions(directory / "dist", version)
    if digest(wheel) != wheel_sha or digest(source) != source_sha:
        raise ValueError("Distributions differ from the build job")
    report = json.loads((directory / "first-use.json").read_text())
    if report["status"] != "PASS" or report["invigil_version"] != version:
        raise ValueError("Expected a passing report from this release")
    (result,) = report["wheels"]
    if result["status"] != "PASS" or result["sha256"] != wheel_sha:
        raise ValueError("First-use evidence does not match the wheel")
    if result["command"] != ["invigil", "evaluate", ".", "--offline", "--format", "json"]:
        raise ValueError("Unexpected first-use operation")
    steps = [(s["name"], s["status"], s["returncode"]) for s in result["steps"]]
    if steps != [(name, "PASS", 0) for name in ("environment", "installation", "inventory", "first-use")]:
        raise ValueError("Missing or failed verification phase")
    versions = [d["version"] for d in result["dependencies"] if d["name"].lower() == "invigil"]
    if versions != [version]:
        raise ValueError("Installed version differs from the candidate")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["record", "verify"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--wheel")
    parser.add_argument("--sdist")
    args = parser.parse_args()
    version = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
    if args.mode == "record":
        wheel, source = distributions(args.directory / "dist", version)
        print(f"wheel={digest(wheel)}")
        print(f"sdist={digest(source)}")
    else:
        verify(args.directory, version, args.wheel, args.sdist)


if __name__ == "__main__":
    main()
