# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — contract of the public parsers and changes of their documents

"""What the fuzzer feeds to the four public parsers, and what they have to do.

Random bytes are hardly ever a JSON object, so a fuzzer that only changes bytes
stays in front of the first check. Here a change replaces, removes, adds or edits
values of a document and keeps its canonical spelling, so the input reaches the
checks behind. The module needs no fuzzer; the tests of the repository use it too.
"""

from __future__ import annotations

import copy
import json
import math
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final, Protocol

from scpn_mirror_core.configuration import configuration_from_bytes
from scpn_mirror_core.errors import (
    DeviceConfigurationError,
    DeviceGeometryError,
    DiagnosticPlanError,
)
from scpn_mirror_core.geometry import geometry_from_bytes
from scpn_mirror_core.observability import plan_from_bytes
from scpn_mirror_core.plan_envelope import envelope_from_bytes

type Place = tuple[Any, Any]
"""An array or object of the document, and the position or key of one value in it."""


class Canonical(Protocol):
    """Any parsed object that serialises canonically."""

    def canonical_bytes(self) -> bytes:
        """Return the canonical serialisation."""
        ...


PARSERS: Final[dict[str, tuple[Callable[[bytes], Canonical], type[Exception]]]] = {
    "configuration": (configuration_from_bytes, DeviceConfigurationError),
    "envelope": (envelope_from_bytes, DiagnosticPlanError),
    "geometry": (geometry_from_bytes, DeviceGeometryError),
    "plan": (plan_from_bytes, DiagnosticPlanError),
}
"""Each public parser with the only exception that it may raise."""
SEEDS: Final = {
    name: (Path(__file__).parent / "seeds" / f"{name}.json").read_bytes()
    for name in PARSERS
}
"""One document for each parser that it accepts."""
VALUES: Final[tuple[object, ...]] = (
    *(None, True, False, 0, 1, -1, 2**63, 10**40, 0.5, -0.0, 1e308, math.inf, math.nan),
    *("", " ", "\x00", "\ud800", "é", "0" * 40, "0" * 64, "a" * 600),
    *([], {}, [[]], [{}], {"": None}),
)
"""Values that a parser has to refuse in most places and to accept in few."""
CHARACTERS: Final = "aZ09 ./\\-_:\n\x00\x7fé\u2028\ud800\U0001f600"
BYTE_CHANGES: Final = 8
"""One change in so many is made to the bytes, for the layer that decodes JSON."""


def check_every_parser(data: bytes) -> list[str]:
    """Give one input to every parser and hold each to its contract.

    Parameters
    ----------
    data
        Arbitrary bytes.

    Returns
    -------
    list[str]
        The names of the parsers that accept the input.

    Raises
    ------
    ValueError
        If a parser accepts bytes that its object does not reproduce. Any
        exception of a parser other than its own type leaves this function too.
    """
    accepted = []
    for name, (parse, refusal) in PARSERS.items():
        try:
            parsed = parse(data)
        except refusal:
            continue
        if parsed.canonical_bytes() != data:
            raise ValueError(f"{name}: accepted a document with a second spelling")
        accepted.append(name)
    return accepted


def canonical(document: object) -> bytes:
    """Spell a JSON value as the packages do.

    Parameters
    ----------
    document
        Any JSON value; NaN and infinity are written as Python writes them.

    Returns
    -------
    bytes
        Sorted keys, no spaces and one newline at the end.
    """
    return (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _places(document: Any) -> list[Place]:
    """Return the place of every value in the document."""
    places: list[Place] = []
    waiting = [document]
    while waiting:
        container = waiting.pop()
        members = (
            container.items() if isinstance(container, dict) else enumerate(container)
        )
        for key, value in members:
            places.append((container, key))
            if isinstance(value, dict | list):
                waiting.append(value)
    return places


def _edited(value: object, choice: random.Random) -> object:
    """Return a value close to the given one, or any other if it has no neighbour."""
    if isinstance(value, str) and value:
        start = choice.randrange(len(value))
        end = choice.randint(start, len(value))
        middle = choice.choice(("", *CHARACTERS, value[start:end] * 2))
        return value[:start] + middle + value[end:]
    if isinstance(value, int | float):
        return choice.choice((value + 1, value - 1, -value, float(value) / 2))
    return copy.deepcopy(choice.choice(VALUES))


def _change(document: Any, choice: random.Random) -> None:
    """Change one value of the document in place."""
    places = _places(document)
    container, key = choice.choice(places)
    kind = choice.randrange(6)
    if kind == 0:
        del container[key]
    elif kind == 1:
        other, name = choice.choice(places)
        container[key] = copy.deepcopy(other[name])
    elif kind == 2:
        container[key] = copy.deepcopy(choice.choice(VALUES))
    elif kind == 3 and isinstance(container, list):
        container.insert(key, copy.deepcopy(container[key]))
    elif kind == 3:
        container[choice.choice(CHARACTERS) * choice.randint(0, 3)] = 0
    else:
        container[key] = _edited(container[key], choice)


def _document(data: bytes, choice: random.Random) -> Any:
    """Return the input as an object with one member of its seed set back, or a seed."""
    try:
        document = json.loads(data)
    except (ValueError, RecursionError):
        document = None
    if not isinstance(document, dict) or not document:
        return json.loads(choice.choice(list(SEEDS.values())))
    seed = max(
        (json.loads(text) for text in SEEDS.values()),
        key=lambda candidate: len(candidate.keys() & document.keys()),
    )
    name = choice.choice(sorted(seed))
    document[name] = seed[name]
    return document


def change_document(
    data: bytes,
    max_size: int,
    seed: int,
    change_bytes: Callable[[bytes, int], bytes],
) -> bytes:
    """Return a changed input, canonical JSON in all but one case of eight.

    Parameters
    ----------
    data
        The input to change. A seed stands in for one that is no JSON object.
    max_size
        The most bytes that the result may have.
    seed
        What decides the change; the same arguments give the same result.
    change_bytes
        The byte mutation of the fuzzer.

    Returns
    -------
    bytes
        The changed input.
    """
    choice = random.Random(seed)
    if choice.randrange(BYTE_CHANGES) == 0:
        return change_bytes(data, max_size)
    document = _document(data, choice)
    try:
        for _ in range(choice.randint(1, 3)):
            _change(document, choice)
            if not document:
                break
        changed = canonical(document)
    except RecursionError:
        return change_bytes(data, max_size)
    return changed if len(changed) <= max_size else change_bytes(data, max_size)
