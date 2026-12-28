"""Check distribution handoff without tokens, network or a package upload."""

import json
import runpy
import tomllib
from pathlib import Path

import pytest
import yaml

from invigil import __version__

ROOT = Path(__file__).resolve().parents[1]
RELEASE = runpy.run_path(str(ROOT / ".github/scripts/release_files.py"))
VERIFY = RELEASE["verify"]


@pytest.fixture
def candidate(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    wheel = dist / f"invigil-{__version__}-py3-none-any.whl"
    source = dist / f"invigil-{__version__}.tar.gz"
    wheel.write_bytes(b"wheel")
    source.write_bytes(b"source")
    hashes = [RELEASE["digest"](path) for path in (wheel, source)]
    report = {
        "status": "PASS",
        "invigil_version": __version__,
        "wheels": [
            {
                "status": "PASS",
                "sha256": hashes[0],
                "command": ["invigil", "evaluate", ".", "--offline", "--format", "json"],
                "dependencies": [{"name": "invigil", "version": __version__}],
                "steps": [
                    {"name": phase, "status": "PASS", "returncode": 0}
                    for phase in ("environment", "installation", "inventory", "first-use")
                ],
            }
        ],
    }
    (tmp_path / "first-use.json").write_text(json.dumps(report))
    return tmp_path, wheel, source, hashes


def test_candidate_matches_release_versions(candidate):
    root, _, _, hashes = candidate
    VERIFY(root, __version__, *hashes)
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"] == __version__
    registry = json.loads((ROOT / "server.json").read_text())
    assert registry["version"] == registry["packages"][0]["version"] == __version__


@pytest.mark.parametrize("case", ["wheel", "source", "extra", "hidden", "missing", "empty", "symlink", "version"])
def test_reject_changed_distributions(candidate, case):
    root, wheel, source, hashes = candidate
    if case == "wheel":
        wheel.write_bytes(b"other wheel")
    elif case == "source":
        source.write_bytes(b"other source")
    elif case == "extra":
        (wheel.parent / "second.whl").touch()
    elif case == "hidden":
        (wheel.parent / ".extra").touch()
    elif case == "missing":
        source.unlink()
    elif case == "empty":
        wheel.write_bytes(b"")
    elif case == "symlink":
        source.rename(root / "saved")
        source.symlink_to(root / "saved")
    else:
        wheel.rename(wheel.parent / "invigil-0.0.1-py3-none-any.whl")
    with pytest.raises(ValueError):
        VERIFY(root, __version__, *hashes)


@pytest.mark.parametrize("case", ["report", "result", "digest", "operation", "phase", "exit", "version", "extra"])
def test_reject_unverified_first_use(candidate, case):
    root, _, _, hashes = candidate
    path = root / "first-use.json"
    report = json.loads(path.read_text())
    result = report["wheels"][0]
    if case == "report":
        report["status"] = "ERROR"
    elif case == "result":
        result["status"] = "FAIL"
    elif case == "digest":
        result["sha256"] = "0" * 64
    elif case == "operation":
        result["command"] = ["invigil", "--version"]
    elif case == "phase":
        result["steps"].pop()
    elif case == "exit":
        result["steps"][-1]["returncode"] = 1
    elif case == "version":
        result["dependencies"][0]["version"] = "0.0.1"
    else:
        report["wheels"].append(result)
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError):
        VERIFY(root, __version__, *hashes)


def test_release_uses_rehearsed_transfer_before_publishing():
    workflows = ROOT / ".github/workflows"
    release = yaml.safe_load((workflows / "release.yml").read_text())
    candidate = yaml.safe_load((workflows / "release-candidate.yml").read_text())
    assert release["jobs"]["candidate"]["uses"] == "./.github/workflows/release-candidate.yml"
    assert candidate["permissions"] == {"contents": "read"}
    assert all("environment" not in job and "permissions" not in job for job in candidate["jobs"].values())
    assert release["jobs"]["release"]["needs"] == "candidate"
    assert release["jobs"]["release"]["environment"] == "pypi"
    steps = release["jobs"]["release"]["steps"]
    actions = [s.get("uses", "").split("@")[0] for s in steps]
    receive = candidate["jobs"]["rehearse"]["steps"][-1]["uses"]
    assert actions.index(receive) < actions.index("pypa/gh-action-pypi-publish")
    assert all("python -m build" not in step.get("run", "") for step in steps)
