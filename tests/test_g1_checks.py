"""G1 checks against synthetic repos, plus the invariant that every FAIL carries a fix."""

from pathlib import Path

import pytest

from invigil.checks import g1_stranger as g1
from invigil.config import InvigilConfig
from invigil.context import Context
from invigil.model import Status

APACHE = "Apache License\nVersion 2.0\n"


def ctx(tmp_path: Path) -> Context:
    return Context(repo=tmp_path, config=InvigilConfig.load(tmp_path))


def test_license_pass(tmp_path):
    (tmp_path / "LICENSE").write_text(APACHE)
    assert g1.license_present(ctx(tmp_path)).status is Status.PASS
    assert g1.license_apache2(ctx(tmp_path)).status is Status.PASS


def test_license_missing_fails_with_fix(tmp_path):
    # license-present is the mandatory check; license-apache2 SKIPs when no file exists
    r = g1.license_present(ctx(tmp_path))
    assert r.status is Status.FAIL
    assert r.fix  # D2: a failing check must tell you how to fix it


def test_license_apache2_skips_when_no_file(tmp_path):
    # When no LICENSE file exists, license-apache2 defers to license-present (SKIP)
    r = g1.license_apache2(ctx(tmp_path))
    assert r.status is Status.SKIP


def test_license_wrong_kind_fails(tmp_path):
    (tmp_path / "LICENSE").write_text("MIT License\n")
    assert g1.license_apache2(ctx(tmp_path)).status is Status.FAIL


def test_readme_length_boundary(tmp_path):
    (tmp_path / "README.md").write_text("\n" * (g1.README_MAX_LINES - 1))
    assert g1.readme_length(ctx(tmp_path)).status is Status.PASS
    (tmp_path / "README.md").write_text("\n" * (g1.README_MAX_LINES + 50))
    r = g1.readme_length(ctx(tmp_path))
    assert r.status is Status.FAIL and str(g1.README_MAX_LINES) in r.fix


def test_quickstart_detected(tmp_path):
    (tmp_path / "README.md").write_text("# App\n\n## Quick Start\n\n```\npip install app\n```\n")
    assert g1.readme_quickstart(ctx(tmp_path)).status is Status.PASS


# Regression: aws/aws-cli ships a README.rst whose "Getting Started" section is a
# real heading, and Invigil reported "no quickstart heading" — a false positive on
# every non-Markdown README. The reader does not care which markup you chose.
def test_quickstart_detected_in_rst(tmp_path):
    (tmp_path / "README.rst").write_text(
        "aws-cli\n=======\n\nSome prose.\n\nGetting Started\n---------------\n\nInstall it.\n"
    )
    r = g1.readme_quickstart(ctx(tmp_path))
    assert r.status is Status.PASS
    assert "README.rst" in r.detail


def test_quickstart_rst_prose_mention_is_not_a_heading(tmp_path):
    # The word appearing in a sentence must not count — only an underlined title does.
    (tmp_path / "README.rst").write_text("aws-cli\n=======\n\nSee getting started elsewhere.\n")
    assert g1.readme_quickstart(ctx(tmp_path)).status is Status.FAIL


def test_quickstart_any_markdown_heading_level(tmp_path):
    (tmp_path / "README.md").write_text("# App\n\n### Installation\n\n```\npip install app\n```\n")
    assert g1.readme_quickstart(ctx(tmp_path)).status is Status.PASS


def test_quickstart_skips_when_no_readme(tmp_path):
    # Absence of a README is readme-present's failure to report, not this check's.
    assert g1.readme_quickstart(ctx(tmp_path)).status is Status.SKIP


def test_env_example_skips_when_no_surface(tmp_path):
    assert g1.env_example(ctx(tmp_path)).status is Status.SKIP


@pytest.mark.parametrize("name", ["tests/helper.py", "test_config.py", "unit/config_test.py", "conftest.py"])
def test_env_example_ignores_test_only_reads(tmp_path, name):
    path = tmp_path / name
    path.parent.mkdir(exist_ok=True)
    path.write_text("import os\nvalue = os.environ['TEST_VALUE']\n")
    assert g1.env_example(ctx(tmp_path)).status is Status.SKIP


def test_env_example_ignores_examples_in_strings(tmp_path):
    (tmp_path / "example.py").write_text("""example = "os.getenv('URL')" """)
    assert g1.env_example(ctx(tmp_path)).status is Status.SKIP


@pytest.mark.parametrize("surface", ["src/app.py", "src/invigil/settings.py", "compose.yml", "docker-compose.yml"])
def test_env_example_requires_documentation_for_runtime_surface(tmp_path, surface):
    repo = tmp_path / "tests" / "checkout"
    path = repo / surface
    path.parent.mkdir(parents=True)
    path.write_text("import os\nvalue = os.getenv('APP_URL')\n" if path.suffix == ".py" else "services: {}\n")
    result = g1.env_example(ctx(repo))
    assert result.status is Status.FAIL and result.fix
    (repo / ".env.example").write_text("APP_URL=\n")
    assert g1.env_example(ctx(repo)).status is Status.PASS


@pytest.mark.parametrize("fn", [g1.license_present, g1.license_apache2, g1.readme_length, g1.readme_quickstart])
def test_all_failures_have_fixes(tmp_path, fn):
    # empty repo -> everything that can fail, fails, and every failure has a fix
    r = fn(ctx(tmp_path))
    if r.status is Status.FAIL:
        assert r.fix, f"{r.check.id} failed without a fix"


# Regression: 7 of 7 repos we told "no LICENSE file" were shipping one — ripgrep
# and bat under Rust's LICENSE-APACHE/LICENSE-MIT pair, curl and jq under the GNU
# COPYING spelling, tqdm under the British LICENCE, chalk lowercase, sphinx as
# LICENSE.rst. A naming convention is not an absence.
@pytest.mark.parametrize(
    "name",
    ["COPYING", "LICENCE", "license", "LICENSE.rst", "LICENSE-APACHE", "LICENSE-MIT", "UNLICENSE", "licence.txt"],
)
def test_license_recognised_under_any_convention(tmp_path, name):
    (tmp_path / name).write_text("MIT License\n")
    r = g1.license_present(ctx(tmp_path))
    assert r.status is Status.PASS and name in r.detail


def test_license_absent_still_fails(tmp_path):
    (tmp_path / "README.md").write_text("# app\n")
    assert g1.license_present(ctx(tmp_path)).status is Status.FAIL


# Regression: asciidoctor/asciidoctor and asciidoctor-pdf ship README.adoc,
# sindresorhus/chalk ships lowercase readme.md. All three were "no README".
@pytest.mark.parametrize("name", ["README.adoc", "readme.md", "README.txt", "Readme.markdown"])
def test_readme_recognised_under_any_convention(tmp_path, name):
    (tmp_path / name).write_text("# thing\n")
    assert g1.readme_present(ctx(tmp_path)).status is Status.PASS
