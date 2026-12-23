# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — installed-wheel contract check tests

"""Every finding of the installed-wheel check fires on its fault.

The hosted installed-wheel job runs the check against a real wheel in clean
base and CAD environments. These tests prove, in the development
environment, that each check reports its fault: a package imported from
the checkout, a missing ``py.typed`` marker, absent or mismatched metadata,
a CAD back-end present where it must be absent, and that an absent CAD
back-end surfaces as the documented ``CadUnavailableError``.
"""

from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
import sysconfig
from pathlib import Path

import coverage
import pytest
from installed_package_check import (
    CONFIGURATION_DOCUMENT,
    check_installed,
    failed,
    layout_findings,
    main,
    metadata_findings,
    public_path_findings,
    report,
)

from scpn_mirror_core import configuration_from_bytes

REPO = Path(__file__).resolve().parents[1]


def test_layout_accepts_an_installed_package_with_its_marker(tmp_path: Path) -> None:
    """A package outside the checkout that ships py.typed passes."""
    package = tmp_path / "site-packages" / "scpn_mirror_core"
    package.mkdir(parents=True)
    (package / "py.typed").write_text("", encoding="utf-8")
    assert layout_findings(package, REPO) == []


def test_layout_rejects_checkout_import_and_omitted_marker(tmp_path: Path) -> None:
    """A checkout import and a wheel without py.typed are both findings."""
    package = tmp_path / "scpn_mirror_core"
    package.mkdir()
    findings = layout_findings(package, tmp_path)
    assert any("imported from the checkout" in item for item in findings)
    assert any("no py.typed" in item for item in findings)


def test_metadata_reports_a_missing_distribution() -> None:
    """An absent distribution is a finding, not an exception."""
    assert metadata_findings("1", "no-such-distribution-for-this-test") == [
        "no-such-distribution-for-this-test is not installed"
    ]


def test_metadata_checks_version_and_requirement() -> None:
    """A real installed distribution passes or fails on exact metadata."""
    version = importlib.metadata.version("scpn-reactor-kernels")
    assert metadata_findings(version, "scpn-reactor-kernels", "cadquery") == []
    findings = metadata_findings("0.0.0", "scpn-reactor-kernels", "absent-package")
    assert any("installed version" in item for item in findings)
    assert any("does not require absent-package" in item for item in findings)


def test_failed_keeps_only_false_checks_in_order() -> None:
    """Only the messages of failed checks are returned."""
    assert failed([(True, "a"), (False, "b"), (False, "c")]) == ["b", "c"]


def test_configuration_document_is_canonical() -> None:
    """The embedded document is the canonical form of a valid configuration."""
    configuration = configuration_from_bytes(CONFIGURATION_DOCUMENT)
    assert configuration.canonical_bytes() == CONFIGURATION_DOCUMENT


@pytest.mark.cad
def test_cad_mode_builds_a_model_where_the_back_end_exists() -> None:
    """With the CAD extra installed, the cad mode has no findings."""
    assert public_path_findings("cad") == []


@pytest.mark.cad
def test_base_mode_reports_a_present_cad_back_end() -> None:
    """The base environment must not carry the CAD extra."""
    assert public_path_findings("base") == [
        "CAD back-end present in the base environment"
    ]


def linked_packages(target: Path, *names: str) -> None:
    """Link installed distributions into a directory that holds nothing else.

    Parameters
    ----------
    target
        Empty directory that becomes the only package path.
    *names
        Distributions installed in this interpreter; every top-level entry
        of each is linked.
    """
    site = [sysconfig.get_path("purelib")]
    for name in names:
        (distribution,) = importlib.metadata.distributions(name=name, path=site)
        entries = {
            Path(file).parts[0]
            for file in distribution.files or []
            if not Path(file).parts[0].startswith((".", "__pycache__"))
        }
        for entry in entries:
            (target / entry).symlink_to(Path(str(distribution.locate_file(entry))))


def test_base_mode_passes_where_the_back_end_is_not_installed(tmp_path: Path) -> None:
    """A real interpreter without cadquery passes the whole base check.

    The process starts without site-packages and sees only the package, the
    kernel library and the coverage tool, so a CAD request meets a back-end
    that is absent. The run passes only if that request raises the
    documented ``CadUnavailableError``.
    """
    packages = tmp_path / "packages"
    packages.mkdir()
    linked_packages(packages, "scpn-reactor-kernels", "coverage", "scpn-mirror-core")
    if not (packages / "scpn_mirror_core").exists():
        (packages / "scpn_mirror_core").symlink_to(REPO / "src" / "scpn_mirror_core")
    environment = {"PATH": os.environ["PATH"], "PYTHONPATH": str(packages)}
    if coverage.Coverage.current() is not None:
        environment["COVERAGE_PROCESS_START"] = str(REPO / "pyproject.toml")
        environment["COVERAGE_FILE"] = str(REPO / ".coverage.base-mode")
    start = (
        "import coverage, runpy, sys; coverage.process_startup(); "
        "sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    )
    checkout = tmp_path / "another-checkout"
    checkout.mkdir()
    done = subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            start,
            str(REPO / "tools" / "installed_package_check.py"),
            "--mode",
            "base",
            "--checkout",
            str(checkout),
        ],
        cwd=REPO,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout == "installed-package: PASS base\n"


@pytest.mark.cad
def test_check_from_the_checkout_fails(capsys: pytest.CaptureFixture[str]) -> None:
    """Run from the source tree, the check refuses the checkout import."""
    findings = check_installed("cad", REPO)
    assert any("imported from the checkout" in item for item in findings)
    assert main(["--mode", "cad", "--checkout", str(REPO)]) == 1
    assert "installed-package: FAIL cad" in capsys.readouterr().err


def test_report_exit_status(capsys: pytest.CaptureFixture[str]) -> None:
    """No findings is a pass; any finding is a failure with its reasons."""
    assert report("base", []) == 0
    assert "installed-package: PASS base" in capsys.readouterr().out
    assert report("base", ["x"]) == 1
    assert "  - x" in capsys.readouterr().err
