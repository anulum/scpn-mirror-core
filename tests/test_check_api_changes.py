# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — API change check tests

"""The API check finds breaking changes and accepts only announced ones.

Every case is a real git repository with a small package, committed once and
changed in the work tree, as a contributor would do it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from check_api_changes import (
    BaseRevisionError,
    announced_names,
    breaking_changes,
    export_source,
    is_announced,
    main,
    package_name,
)

REPO = Path(__file__).resolve().parents[1]
MODULE = '''"""Small package."""

__all__ = ["RATIO", "__version__", "area", "volume"]
__version__ = "0.1.0"
RATIO = 2.0


def area(radius: float, *, scale: float = 1.0) -> float:
    """Return an area."""
    return radius * radius * scale


def volume(radius: float) -> float:
    """Return a volume."""
    return radius**3
'''


def git(root: Path, *args: str) -> None:
    """Run one git command in a test repository.

    Parameters
    ----------
    root
        Work tree.
    *args
        Arguments after ``git``.
    """
    program = shutil.which("git")
    assert program is not None
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    plain = ["-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    subprocess.run([program, *identity, *plain, *args], cwd=root, check=True)


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    """Return a repository whose one commit holds the package.

    Parameters
    ----------
    tmp_path
        Directory of the test.

    Returns
    -------
    Path
        Root of the work tree.
    """
    source = tmp_path / "src" / "small"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text(MODULE, encoding="utf-8")
    (tmp_path / "changelog.d").mkdir()
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "src")
    git(tmp_path, "commit", "-q", "-m", "seed")
    return tmp_path


def change(root: Path, before: str, after: str) -> None:
    """Replace one part of the package source in the work tree.

    Parameters
    ----------
    root
        Work tree.
    before
        Text that occurs once.
    after
        Its replacement.
    """
    path = root / "src" / "small" / "__init__.py"
    text = path.read_text(encoding="utf-8")
    assert text.count(before) == 1
    path.write_text(text.replace(before, after), encoding="utf-8")


def test_an_unchanged_package_passes(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same source has no breaking change."""
    assert main(["--root", str(repository), "--base", "HEAD"]) == 0
    assert "PASS against HEAD, breaking changes 0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("before", "after", "path"),
    [
        ("radius: float, *, scale", "radius: float, height: float, *, scale", "area"),
        ("scale: float = 1.0", "scale: float = 3.0", "area"),
        ("RATIO = 2.0", "", "RATIO"),
        ("def volume(radius", "def solid(radius", "volume"),
    ],
)
def test_a_breaking_change_needs_an_announcement(
    repository: Path,
    capsys: pytest.CaptureFixture[str],
    before: str,
    after: str,
    path: str,
) -> None:
    """A break fails until a fragment names the object in backticks."""
    change(repository, before, after)
    arguments = ["--root", str(repository), "--base", "HEAD"]
    assert main(arguments) == 1
    assert f"NOT ANNOUNCED small.{path}: " in capsys.readouterr().out
    fragment = repository / "changelog.d" / "api.changed.md"
    fragment.write_text(f"`{path}` changed for its callers.\n", encoding="utf-8")
    assert main(arguments) == 0
    assert f"api-check: announced small.{path}: " in capsys.readouterr().out


def test_an_optional_parameter_and_a_new_value_break_nothing(
    repository: Path,
) -> None:
    """A caller of the old version needs no change for either."""
    change(repository, "volume(radius: float)", "volume(radius: float, k: int = 1)")
    change(repository, '"0.1.0"', '"0.2.0"')
    assert breaking_changes(repository, "HEAD") == {}


def test_only_changed_and_removed_fragments_announce(repository: Path) -> None:
    """A name in an ``added`` fragment announces no break."""
    folder = repository / "changelog.d"
    (folder / "a.added.md").write_text("`area`", encoding="utf-8")
    (folder / "b.removed.md").write_text("`volume()` and plain", encoding="utf-8")
    (folder / "c.changed.md").write_text("`small.RATIO`", encoding="utf-8")
    assert announced_names(repository) == {"volume", "small.RATIO"}


def test_an_announced_name_matches_whole_segments_only() -> None:
    """A shortened name is the dotted end of the path, never a part of a word."""
    assert is_announced("small.area", frozenset({"area"}))
    assert is_announced("small.area", frozenset({"small.area"}))
    assert not is_announced("small.subarea", frozenset({"area"}))


def test_an_unknown_base_is_a_failure(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A base that cannot be read never counts as unchanged."""
    assert main(["--root", str(repository), "--base", "no-such-branch"]) == 2
    assert "FAIL no commit 'no-such-branch'" in capsys.readouterr().out


def test_a_base_without_source_is_a_failure(repository: Path, tmp_path: Path) -> None:
    """A commit without ``src``, or without the package, is refused."""
    git(repository, "rm", "-q", "--cached", "-r", "src")
    git(repository, "commit", "-q", "--allow-empty", "-m", "no source")
    with pytest.raises(BaseRevisionError, match="no source at 'HEAD'"):
        export_source(repository, "HEAD", tmp_path)
    (repository / "src" / "note.txt").write_text("x", encoding="utf-8")
    git(repository, "add", "src/note.txt")
    git(repository, "commit", "-q", "-m", "other source")
    with pytest.raises(BaseRevisionError, match="no package small at 'HEAD'"):
        breaking_changes(repository, "HEAD")


def test_the_repository_holds_exactly_one_package(repository: Path) -> None:
    """A second package makes the question ambiguous and is refused."""
    assert package_name(repository) == "small"
    (repository / "src" / "other").mkdir()
    (repository / "src" / "other" / "__init__.py").touch()
    with pytest.raises(BaseRevisionError, match="holds 2 packages"):
        package_name(repository)


def run_tool(repository: Path, environment: dict[str, str]) -> tuple[int, str]:
    """Start the tool as CI does, with additions to the environment.

    Parameters
    ----------
    repository
        Work tree under test.
    environment
        Variables that replace those of this process.

    Returns
    -------
    tuple[int, str]
        Exit status and standard output.
    """
    completed = subprocess.run(
        [
            sys.executable,
            str(REPO / "tools" / "check_api_changes.py"),
            "--root",
            str(repository),
        ],
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.stderr == ""
    return completed.returncode, completed.stdout


def test_the_environment_names_the_base(repository: Path) -> None:
    """CI passes the commit before the push; without it ``origin/main`` counts."""
    status, output = run_tool(repository, {"API_BASE_REVISION": "HEAD"})
    assert (status, "PASS against HEAD" in output) == (0, True)
    status, output = run_tool(repository, {"API_BASE_REVISION": ""})
    assert (status, "no commit 'origin/main'" in output) == (2, True)


def test_a_machine_without_git_fails(repository: Path, tmp_path: Path) -> None:
    """Without git the base cannot be read, so the check does not pass."""
    status, output = run_tool(repository, {"PATH": str(tmp_path / "no-bin")})
    assert (status, output) == (2, "api-check: FAIL git is not installed\n")
