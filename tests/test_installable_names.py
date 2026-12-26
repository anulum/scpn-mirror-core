# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — names of distributions that the project asks for
"""Every distribution that the project asks for by name is one the registry serves.

A name that nobody has registered belongs to whoever registers it first, and an
installer would run that code. A lock holds digests of files from the registry, so
a name in a lock is registered. The distributions of this family are not in the
registry: every requirement on one has the address of its repository.
"""

from __future__ import annotations

import re
import tomllib
from fnmatch import fnmatch
from pathlib import Path

import pytest
from test_surface_enrollment import tracked_files

ROOT = Path(__file__).resolve().parents[1]

COMMAND = re.compile(
    r"\b(?:pipx?|uv) (?:install|add|pip install)\b((?:\\\n|[^\n`)#;&|])*)"
)
"""An installation with its arguments, over continued lines, in a script or a text."""

VALUED = {"-r", "-c", "-e", "--requirement", "--constraint", "--editable", "--target"}
VALUED |= {"--wheel-dir", "--python"}
"""Options that take the next word as their value."""

ADDRESS = re.compile(r"\S+ ?@ ?(?:git\+)?https://\S+")
"""A requirement that says itself where the distribution comes from."""


def normal(name: str) -> str:
    """Return the form in which the registry compares two names."""
    return re.sub(r"[-_.]+", "-", name).lower()


def registered() -> set[str]:
    """Return the names that a hash-locked requirements file takes from the registry."""
    files = ROOT.glob("requirements*.txt")
    locks = [path.read_text(encoding="utf-8") for path in files]
    pins = re.findall(r"(?m)^([A-Za-z0-9._-]+)(?:\[[^\]]*\])?==", "\n".join(locks))
    return {normal(name) for name in pins}


def asked_for(text: str) -> list[str]:
    """Return the names that the installations of a text ask the registry for.

    Paths, archives and requirements with an address of their own need no registry.
    """
    found: list[str] = []
    for command in COMMAND.findall(text):
        plain = ADDRESS.sub(" ", re.sub(r"[\"'\\]", " ", command))
        words = plain.split()
        for before, word in zip(["", *words], words, strict=False):
            name = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", word)
            if before in VALUED or not name or "/" in word or word.endswith(".whl"):
                continue
            found.append(normal(name[0]))
    return found


def tracked(*patterns: str) -> list[str]:
    """Return the tracked files that a reader or a machine takes commands from.

    The change log tells what earlier releases said; it is no instruction.
    """
    names = set(tracked_files(ROOT)) - {"CHANGELOG.md"}
    return sorted(name for name in names if any(fnmatch(name, one) for one in patterns))


@pytest.mark.parametrize("name", tracked("*pyproject.toml"))
def test_every_declared_dependency_is_registered_or_has_an_address(name: str) -> None:
    """Extras, groups and build requirements count as much as the dependencies."""
    document = tomllib.loads((ROOT / name).read_text(encoding="utf-8"))
    project = document["project"]
    wanted = [*project.get("dependencies", []), *document["build-system"]["requires"]]
    for extra in project.get("optional-dependencies", {}).values():
        wanted.extend(extra)
    for group in document.get("dependency-groups", {}).values():
        wanted.extend([one for one in group if isinstance(one, str)])
    names = {
        normal(re.split(r"[^A-Za-z0-9._-]", one)[0])
        for one in wanted
        if not ADDRESS.match(one)
    }
    assert names
    assert names <= registered()


def test_every_install_command_names_a_registered_distribution() -> None:
    """Documents, workflows, scripts and messages of the package are read alike."""
    asked: dict[str, list[str]] = {}
    for name in tracked("*.md", "*.py", "*.sh", "*.yml", "*.yaml", "Makefile"):
        if name.startswith("tests/"):
            continue
        for one in asked_for((ROOT / name).read_text(encoding="utf-8")):
            asked.setdefault(one, []).append(name)
    known = registered()
    assert {one: names for one, names in asked.items() if one not in known} == {}


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("pip install one 'Two[extra]>=2' three_x==1", ["one", "two", "three-x"]),
        ("run `pip install one`, then two", ["one"]),
        ("pip install \\\n  --no-deps one \\\n  two\nthree", ["one", "two"]),
        ("pip install -r requirements-dev.txt -e . ./part dist/a.whl", []),
        ('pip install "one[x] @ git+https://example.org/one.git@v1" two', ["two"]),
        ("uv pip install one && uv add two; pipx install 3d", ["one", "two", "3d"]),
    ],
)
def test_the_reader_finds_the_names_of_a_command(text: str, names: list[str]) -> None:
    """Options, paths and addresses are no names; a continued line is one command."""
    assert asked_for(text) == names
