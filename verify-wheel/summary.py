"""Write only known phase names, statuses and the digest to GitHub's output files."""

import json
import re
import sys
from pathlib import Path

PHASES = ("environment", "installation", "inventory", "first-use")
STATUS = {"PASS", "FAIL", "ERROR", "NOT_RUN"}


def summarize(report):
    status = report["status"]
    if status not in {"PASS", "FAIL", "ERROR"}:
        raise ValueError("Unknown verification status")
    lines = [f"### Invigil wheel verification — {status}", ""]
    wheel = next(iter(report["wheels"]), {})
    digest = wheel.get("sha256", "")
    if digest:
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Invalid wheel digest")
        lines.extend([f"SHA-256 `{digest}`", ""])
    if wheel:
        lines.extend(["| Phase | Result | Exit code |", "| --- | --- | --- |"])
        for phase, step in zip(PHASES, wheel["steps"], strict=True):
            code = step["returncode"]
            if step["name"] != phase or step["status"] not in STATUS or not (code is None or isinstance(code, int)):
                raise ValueError("Invalid phase evidence")
            lines.append(f"| {phase} | {step['status']} | {code if code is not None else '—'} |")
    if status == "FAIL":
        if wheel["steps"][-1]["returncode"] == 0:
            lines.append("\nThe command exited successfully but its output lacked the expected text.")
        else:
            lines.append("\nInstallation succeeded. Check the installed command and packaged files.")
    elif status == "ERROR":
        lines.append("\nCheck the wheel selection, command and setup. Review the JSON report for details.")
    return digest, "\n".join(lines)


if __name__ == "__main__":
    digest, markdown = summarize(json.loads(Path(sys.argv[1]).read_text()))
    with Path(sys.argv[2]).open("a") as summary:
        print(markdown, file=summary)
    with Path(sys.argv[3]).open("a") as output:
        print(f"sha256={digest}", file=output)
