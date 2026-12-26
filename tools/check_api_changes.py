# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — check of the public Python API against a base revision

"""Refuse a change that breaks a caller of the public API without saying so.

The package at a base revision is compared with the package of the work tree
by griffe, from the source alone and without importing it. A removed name, a
parameter that moved, vanished or became required, a changed default and a
removed base class are such changes; the value of a constant is not one. Each
is accepted when a change fragment of the type ``changed`` or ``removed`` names
it in backticks, because a reader of the changelog then learns of it; every
other one fails the check.
"""

from __future__ import annotations

import argparse
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Final

import griffe

BASE_VARIABLE: Final = "API_BASE_REVISION"
DEFAULT_BASE: Final = "origin/main"
ANNOUNCING_TYPES: Final = ("changed", "removed")
NAMED: Final = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]*)(?:\(\))?`")


class BaseRevisionError(ValueError):
    """The base revision holds no readable package source."""


def package_name(root: Path) -> str:
    """Return the name of the one package under ``src``.

    Parameters
    ----------
    root
        Repository root.

    Returns
    -------
    str
        Import name of the package.

    Raises
    ------
    BaseRevisionError
        If ``src`` holds no package or more than one.
    """
    names = sorted(path.parent.name for path in root.glob("src/*/__init__.py"))
    if len(names) != 1:
        raise BaseRevisionError(f"src holds {len(names)} packages, expected one")
    return names[0]


def announced_names(root: Path) -> frozenset[str]:
    """Return the names that the change fragments announce as changed or removed.

    Parameters
    ----------
    root
        Repository root.

    Returns
    -------
    frozenset[str]
        Every name in backticks of the fragments of the announcing types.
    """
    names: set[str] = set()
    for kind in ANNOUNCING_TYPES:
        for fragment in root.glob(f"changelog.d/*.{kind}.md"):
            names.update(NAMED.findall(fragment.read_text(encoding="utf-8")))
    return frozenset(names)


def export_source(root: Path, revision: str, target: Path) -> None:
    """Write the ``src`` tree of one revision into a directory.

    Parameters
    ----------
    root
        Repository root.
    revision
        Commit, branch or tag to read.
    target
        Existing directory that receives the tree.

    Raises
    ------
    BaseRevisionError
        If git is missing, or the revision or its ``src`` tree cannot be read.
    """
    git = shutil.which("git")
    if git is None:
        raise BaseRevisionError("git is not installed")
    commit = subprocess.run(
        [git, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if commit.returncode != 0:
        raise BaseRevisionError(f"no commit {revision!r}: {commit.stderr.strip()}")
    archive = subprocess.run(
        [git, "archive", "--format=tar", commit.stdout.strip(), "src"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if archive.returncode != 0:
        message = archive.stderr.decode("utf-8", "replace").strip()
        raise BaseRevisionError(f"no source at {revision!r}: {message}")
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tree:
        tree.extractall(target, filter="data")


def is_announced(path: str, names: frozenset[str]) -> bool:
    """Tell whether an announced name denotes one object of the package.

    Parameters
    ----------
    path
        Full dotted path of the object.
    names
        Announced names, complete or shortened from the left.

    Returns
    -------
    bool
        ``True`` when a name equals the path or its dotted end.
    """
    return any(path == name or path.endswith(f".{name}") for name in names)


def breaking_changes(root: Path, revision: str) -> dict[str, list[str]]:
    """Compare the public API of the work tree with one revision.

    Parameters
    ----------
    root
        Repository root.
    revision
        Base revision.

    Returns
    -------
    dict[str, list[str]]
        Kinds of the breaking changes under the path of the changed object.

    Raises
    ------
    BaseRevisionError
        If the package cannot be read at the base revision.
    """
    package = package_name(root)
    with tempfile.TemporaryDirectory() as folder:
        export_source(root, revision, Path(folder))
        base = Path(folder) / "src"
        if not (base / package / "__init__.py").is_file():
            raise BaseRevisionError(f"no package {package} at {revision!r}")
        old = griffe.load(package, search_paths=[base], allow_inspection=False)
        new = griffe.load(package, search_paths=[root / "src"], allow_inspection=False)
        found: dict[str, list[str]] = {}
        for change in griffe.find_breaking_changes(old, new):
            found.setdefault(change.obj.path, []).append(change.kind.value)
    return found


def main(argv: list[str] | None = None) -> int:
    """Run the check from the command line.

    Parameters
    ----------
    argv
        Argument vector; ``None`` reads ``sys.argv``.

    Returns
    -------
    int
        ``0`` when every breaking change is announced, ``1`` when one is not,
        ``2`` when the base revision cannot be read.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).parents[1])
    parser.add_argument(
        "--base",
        default=os.environ.get(BASE_VARIABLE) or DEFAULT_BASE,
        help=f"base revision; {BASE_VARIABLE} or {DEFAULT_BASE} by default",
    )
    args = parser.parse_args(argv)
    try:
        found = breaking_changes(args.root, args.base)
    except BaseRevisionError as error:
        print(f"api-check: FAIL {error}")
        return 2
    names = announced_names(args.root)
    silent = 0
    for path, kinds in sorted(found.items()):
        announced = is_announced(path, names)
        silent += not announced
        state = "announced" if announced else "NOT ANNOUNCED"
        print(f"api-check: {state} {path}: {', '.join(kinds)}")
    if silent:
        print(f"api-check: FAIL {silent} breaking changes without a change fragment")
        return 1
    print(f"api-check: PASS against {args.base}, breaking changes {len(found)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
