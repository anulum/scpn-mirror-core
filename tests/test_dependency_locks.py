# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — dependency lock integrity tests

"""Hash-locked install sets stay complete and agree with their inputs."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
LOCKS = sorted(REPO.glob("requirements-*.txt"))
PYLOCKS = sorted(REPO.glob("pylock*.toml"))
PYPROJECT = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
GROUPS: dict[str, list[Any]] = PYPROJECT["dependency-groups"]
WORKFLOWS = sorted((REPO / ".github" / "workflows").glob("*.yml"))
KERNEL_PIN = re.compile(
    r"scpn-reactor-kernels(?:\[[a-z,]+\])? @ "
    r"git\+https://github\.com/anulum/scpn-reactor-kernels\.git@([0-9a-f]{40})"
)
KERNEL_ARCHIVE = re.compile(r"scpn-reactor-kernels/archive/([0-9a-f]{40})\.tar\.gz")
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==(\S+)$")
ACCEPTED_INSTALL = re.compile(
    r"pip install (?:--require-hashes -r \S+(?: -r \S+)*"
    r"|--no-deps -e \.|--no-deps dist/\*\.whl)$"
)


def _normalise(name: str) -> str:
    """Return the PEP 503 normalised form of a distribution name.

    Parameters
    ----------
    name
        Distribution name as written in a requirement.

    Returns
    -------
    str
        Lower-case name with runs of ``-``, ``_`` and ``.`` collapsed to ``-``.
    """
    return re.sub(r"[-_.]+", "-", name).lower()


def _entries(lock: Path) -> list[str]:
    """Split a lock file into its requirement entries.

    Parameters
    ----------
    lock
        Hash-locked requirement file.

    Returns
    -------
    list of str
        One string per requirement, continuation lines included.
    """
    entries: list[str] = []
    for line in lock.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith(" "):
            entries[-1] += "\n" + line
        else:
            entries.append(line)
    return entries


def _pins(lock: Path) -> dict[str, str]:
    """Return the exact pins of one lock.

    Parameters
    ----------
    lock
        Hash-locked requirement file.

    Returns
    -------
    dict[str, str]
        Version of each distribution under its normalised name.
    """
    return {
        _normalise(match.group(1)): match.group(2)
        for entry in _entries(lock)
        if (match := PIN.match(entry.split(" \\", 1)[0]))
    }


def test_every_dependency_group_has_its_lock() -> None:
    """Each group of pyproject.toml is compiled into the lock of its name."""
    names = {lock.name for lock in LOCKS}
    assert {"test", "dev", "build", "audit"} <= set(GROUPS)
    assert {f"requirements-{group}.txt" for group in GROUPS} <= names


@pytest.mark.parametrize("lock", LOCKS, ids=lambda path: path.name)
def test_every_locked_requirement_carries_a_digest(lock: Path) -> None:
    """Every entry is an exact pin or archive with at least one sha256 digest."""
    entries = _entries(lock)
    assert entries, lock.name
    for entry in entries:
        head = entry.split(" \\", 1)[0]
        assert "==" in head or " @ https://" in head, head
        assert "--hash=sha256:" in entry, head


@pytest.mark.parametrize("lock", [*LOCKS, *PYLOCKS], ids=lambda path: path.name)
def test_every_lock_is_regenerated_by_make(lock: Path) -> None:
    """``make lock`` writes every committed lock file."""
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    assert f"> {lock.name}" in makefile, lock.name


@pytest.mark.parametrize("group", GROUPS)
def test_group_pins_are_exact_and_locked_unchanged(group: str) -> None:
    """Each tool of a group is pinned exactly and locked at the same version."""
    locked = _pins(REPO / f"requirements-{group}.txt")
    for requirement in GROUPS[group]:
        if isinstance(requirement, dict):
            included = _pins(REPO / f"requirements-{requirement['include-group']}.txt")
            assert included.items() <= locked.items()
            continue
        match = PIN.match(requirement)
        assert match, requirement
        assert locked.get(_normalise(match.group(1))) == match.group(2), requirement


@pytest.mark.parametrize("lock", PYLOCKS, ids=lambda path: path.name)
def test_every_pylock_package_is_content_addressed(lock: Path) -> None:
    """Each package names its commit, or a sha256 digest for every archive."""
    document = tomllib.loads(lock.read_text(encoding="utf-8"))
    assert document["lock-version"] == "1.0"
    assert document["requires-python"] == PYPROJECT["project"]["requires-python"]
    for package in document["packages"]:
        if "vcs" in package:
            assert re.fullmatch(r"[0-9a-f]{40}", package["vcs"]["commit-id"])
            continue
        archives = [*package.get("wheels", [])]
        archives += [package["sdist"]] if "sdist" in package else []
        assert archives, package["name"]
        for archive in archives:
            assert re.fullmatch(r"[0-9a-f]{64}", archive["hashes"]["sha256"])


def test_pylock_files_carry_the_declared_kernel_and_the_cad_back_end() -> None:
    """Both runtime locks hold the pinned kernel; only the CAD lock adds packages."""
    (declared,) = set(KERNEL_PIN.findall(str(PYPROJECT["project"])))
    packages = {
        lock.name: tomllib.loads(lock.read_text(encoding="utf-8"))["packages"]
        for lock in PYLOCKS
    }
    assert set(packages) == {"pylock.toml", "pylock.cad.toml"}
    for name, entries in packages.items():
        (kernel,) = [e for e in entries if e["name"] == "scpn-reactor-kernels"]
        assert kernel["vcs"]["commit-id"] == declared, name
    assert len(packages["pylock.toml"]) == 1
    versions = {
        entry["name"]: entry.get("version") for entry in packages["pylock.cad.toml"]
    }
    locked = _pins(REPO / "requirements-cad.txt")
    assert locked["cadquery"] == versions["cadquery"]
    assert locked["gmsh"] == versions["gmsh"]


def test_kernel_archive_matches_the_declared_commit() -> None:
    """The kernel archive lock names the commit pinned in pyproject.toml."""
    pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    declared = set(KERNEL_PIN.findall(pyproject))
    kernel_files = [REPO / "requirements-kernels.in", REPO / "requirements-kernels.txt"]
    if not declared:
        assert not any(path.exists() for path in kernel_files)
        return
    assert len(declared) == 1, declared
    for path in kernel_files:
        assert set(KERNEL_ARCHIVE.findall(path.read_text(encoding="utf-8"))) == declared


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_workflows_install_only_from_locks(workflow: Path) -> None:
    """Every CI install is hash-locked, the package itself, or a built wheel."""
    for line in workflow.read_text(encoding="utf-8").splitlines():
        command = line.strip().removeprefix("run: ")
        if "pip install" in command:
            assert ACCEPTED_INSTALL.search(command), command


def test_dependabot_skips_the_derived_cad_lock() -> None:
    """Dependabot never bumps a transitive pin of the derived CAD lock alone."""
    config = (REPO / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    if (REPO / "requirements-cad.txt").exists():
        assert '- "requirements-cad.txt"' in config
