"""Exercise the exact Bash verification step with the current installed CLI."""

import hashlib
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from invigil.cli import main

ROOT = Path(__file__).resolve().parents[1]
ACTION = yaml.safe_load((ROOT / "verify-wheel/action.yml").read_text())
DEMO = runpy.run_path(str(ROOT / "examples/first-use-demo/run.py"))


def run_step(tmp_path, pattern, command="", expected=""):
    # Stand in for prepare's pip installation, keeping the normal test suite offline.
    work = tmp_path / "runner temp"
    work.mkdir()
    (work / "tool").symlink_to(sys.prefix, target_is_directory=True)
    report = work / "first-use.json"
    verify = ACTION["runs"]["steps"][-1]
    result = subprocess.run(
        ["bash", "-e", "-c", verify["run"]],
        cwd=tmp_path,
        env={
            **os.environ,
            "GITHUB_ACTION_PATH": str(ROOT / "verify-wheel"),
            "GITHUB_OUTPUT": str(work / "output"),
            "GITHUB_STEP_SUMMARY": str(work / "summary"),
            "WHEEL": pattern,
            "COMMAND": command,
            "EXPECT": expected,
            "WHEELHOUSE": str(tmp_path),
            "REPORT": str(report),
        },
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert report.is_file(), result.stderr
    data = json.loads(report.read_text())
    summary = (work / "summary").read_text()
    assert data["status"] in summary
    digest = data["wheels"][0]["sha256"] if data["wheels"] else ""
    assert (work / "output").read_text().strip() == f"sha256={digest}"
    assert digest in summary
    return result.returncode, data


@pytest.mark.parametrize("fixed", [False, True])
def test_action_preserves_install_and_first_use_evidence(tmp_path, fixed):
    directory = tmp_path / "built wheels"
    directory.mkdir()
    wheel = DEMO["build_fixture"](directory, include_data=fixed)
    code, report = run_step(tmp_path, "built wheels/*.whl", '["hello-firstuse"]', DEMO["GREETING"])
    assert code == (0 if fixed else 1)
    assert report["status"] == ("PASS" if fixed else "FAIL")
    (result,) = report["wheels"]
    assert result["sha256"] == hashlib.sha256(wheel.read_bytes()).hexdigest()
    assert result["steps"][1]["status"] == "PASS"
    assert result["phase"] == "first-use"
    if not fixed:
        assert "FileNotFoundError" in result["output"]


def test_action_passes_literal_argv_and_detects_wrong_output(tmp_path):
    wheel = DEMO["build_fixture"](tmp_path, include_data=True)
    marker = tmp_path / "unexpected"
    command = ["python", "-c", "import sys; print(sys.argv[1])", f"two words $(touch '{marker}')", ""]
    code, report = run_step(tmp_path, wheel.name, json.dumps(command), "absent greeting")
    assert code == 1 and report["status"] == "FAIL"
    (result,) = report["wheels"]
    assert result["command"] == command and result["steps"][-1]["returncode"] == 0
    assert result["output"].strip() == command[3]
    assert "expected text" in result["detail"]
    summary = (tmp_path / "runner temp/summary").read_text()
    assert "lacked the expected text" in summary
    assert command[3] not in summary and "two words" not in summary
    assert not marker.exists()


@pytest.mark.parametrize("count", [0, 2])
def test_action_rejects_ambiguous_globs_before_install(tmp_path, count):
    for i in range(count):
        (tmp_path / f"{i}.whl").touch()
    code, report = run_step(tmp_path, "*.whl")
    assert code == 2 and report["status"] == "ERROR"
    assert "exactly one" in report["detail"] and not report["wheels"]


@pytest.mark.parametrize("value", ["invalid", "[]", "null", '"python"', '{"cmd":"python"}', '["python", 1]'])
def test_invalid_json_command_is_a_configuration_error(tmp_path, value, capsys):
    assert main(["verify", "candidate.whl", "--cmd-json", value, "--format", "json"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "ERROR" and "--cmd-json" in report["detail"]
    assert report["wheels"] == []


def test_command_forms_are_mutually_exclusive():
    with pytest.raises(SystemExit) as exc:
        main(["verify", "candidate.whl", "--cmd-json", '["python"]', "--cmd", "python"])
    assert exc.value.code == 2


def test_action_automatic_probe_with_literal_brackets(tmp_path):
    directory = tmp_path / "[build]"
    directory.mkdir()
    wheel = DEMO["build_fixture"](directory, include_data=True)
    code, report = run_step(tmp_path, str(wheel))
    assert code == 0 and report["wheels"][0]["command"] == ["hello-firstuse", "--help"]


def test_report_path_is_declared_for_failure_uploads():
    workflow = yaml.safe_load((ROOT / ".github/workflows/wheel-first-use-preview.yml").read_text())
    steps = workflow["jobs"]["first-use"]["steps"]
    assert ACTION["outputs"]["report"]["value"] == "${{ steps.prepare.outputs.report }}"
    callers = [step["id"] for step in steps if step.get("uses") == "./verify-wheel"]
    assert callers == ["candidate", "broken"]
    upload = steps[-1]
    assert upload["if"] == "always()"
    assert all(f"steps.{name}.outputs.report" in upload["with"]["path"] for name in callers)
