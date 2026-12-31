# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — public parser property tests

"""Property and fuzz cases for the four public JSON parsers.

Each parser takes untrusted bytes. The contract under test is the same for
all four: for any input the parser either raises the package's own error
type or returns an object whose canonical bytes are exactly the input. No
other exception may escape, and no second byte form may be accepted for
one object. Inputs are arbitrary bytes, single-byte mutations of a valid
document, leaf substitutions with arbitrary JSON values, and deep nesting.
Hypothesis runs derandomised so the hosted gate is reproducible.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, fields, is_dataclass, replace
from pathlib import Path
from typing import Any, Protocol, get_args, get_type_hints

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from test_configuration import synthetic_configuration

from geometry_fixtures import reference_geometry
from observability_fixtures import synthetic_plan
from scpn_mirror_core.configuration import (
    configuration_from_bytes,
    configuration_from_record,
)
from scpn_mirror_core.errors import (
    DeviceConfigurationError,
    DeviceGeometryError,
    DiagnosticPlanError,
)
from scpn_mirror_core.geometry import geometry_from_bytes, geometry_from_record
from scpn_mirror_core.observability import plan_from_bytes, plan_from_record
from scpn_mirror_core.plan_envelope import envelope_from_bytes, envelope_from_record

ENVELOPE_FIXTURE = Path(__file__).parent / "data" / "plan_envelope_fixture.json"

PROPERTY_SETTINGS = settings(
    max_examples=200,
    derandomize=True,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


# CPython 3.14 follows nested JSON as far as the stack of the thread reaches, and the
# main thread has the stack of the machine. With this size every supported interpreter
# stops before 100 000 levels. CPython 3.13 counts to 10 000 instead and needs more
# than 1 MiB for them.
FIXED_STACK = 4 * 1024 * 1024


class Canonical(Protocol):
    """Any parsed object that serialises canonically."""

    def canonical_bytes(self) -> bytes:
        """Return the canonical serialisation."""
        ...


@dataclass(frozen=True)
class Parser:
    """One public parser, its error type and one valid document.

    Attributes
    ----------
    name
        Test identifier.
    parse
        The public bytes parser.
    read
        The public reader of the decoded record.
    error
        The only exception type the parser may raise.
    valid
        Canonical bytes of one valid document.
    """

    name: str
    parse: Callable[[bytes], Canonical]
    read: Callable[[dict[str, Any]], Canonical]
    error: type[Exception]
    valid: bytes


def _envelope_bytes() -> bytes:
    """Return the canonical bytes of the committed envelope fixture."""
    document = json.loads(ENVELOPE_FIXTURE.read_bytes().decode("utf-8"))
    return envelope_from_record(document["envelope"]).canonical_bytes()


PARSERS = (
    Parser(
        "configuration",
        configuration_from_bytes,
        configuration_from_record,
        DeviceConfigurationError,
        synthetic_configuration().canonical_bytes(),
    ),
    Parser(
        "plan",
        plan_from_bytes,
        plan_from_record,
        DiagnosticPlanError,
        synthetic_plan().canonical_bytes(),
    ),
    Parser(
        "geometry",
        geometry_from_bytes,
        geometry_from_record,
        DeviceGeometryError,
        reference_geometry().canonical_bytes(),
    ),
    Parser(
        "envelope",
        envelope_from_bytes,
        envelope_from_record,
        DiagnosticPlanError,
        _envelope_bytes(),
    ),
)

JSON_VALUES = st.recursive(
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=20),
    lambda children: (
        st.lists(children, max_size=4)
        | st.dictionaries(st.text(max_size=10), children, max_size=4)
    ),
    max_leaves=12,
)


def assert_contract(parser: Parser, data: bytes) -> None:
    """Check the parser contract on one input.

    Parameters
    ----------
    parser
        Parser under test.
    data
        Arbitrary input bytes.
    """
    try:
        parsed = parser.parse(data)
    except parser.error:
        return
    assert parsed.canonical_bytes() == data


def call_on_fixed_stack(function: Callable[..., object], *arguments: object) -> None:
    """Call a function in a thread with a small stack.

    The C library may hand it the stack of a thread that has ended, up to four times
    as large, so a document that has to be too deep must not fit into that either.

    Parameters
    ----------
    function
        Function under test; its exception reaches the caller.
    *arguments
        Arguments of the function.
    """
    previous = threading.stack_size(FIXED_STACK)
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(function, *arguments).result()
    finally:
        threading.stack_size(previous)


def _leaf_paths(value: Any, prefix: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """List the paths of every leaf in a JSON value."""
    if isinstance(value, dict):
        return [
            path
            for key, child in value.items()
            for path in _leaf_paths(child, (*prefix, key))
        ]
    if isinstance(value, list):
        return [
            path
            for index, child in enumerate(value)
            for path in _leaf_paths(child, (*prefix, index))
        ]
    return [prefix]


def _replace(value: Any, path: tuple[Any, ...], new: Any) -> Any:
    """Return a copy of a JSON value with one leaf replaced."""
    if not path:
        return new
    head, *rest = path
    if isinstance(value, dict):
        return {**value, head: _replace(value[head], tuple(rest), new)}
    copy = list(value)
    copy[head] = _replace(copy[head], tuple(rest), new)
    return copy


def _canonical(value: Any) -> bytes:
    """Serialise a JSON value in the packages' canonical spelling."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return (text + "\n").encode("utf-8")


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
def test_valid_document_round_trips(parser: Parser) -> None:
    """The valid seed document is accepted and reproduced byte for byte."""
    assert parser.parse(parser.valid).canonical_bytes() == parser.valid


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
@PROPERTY_SETTINGS
@given(data=st.binary(max_size=2048))
def test_arbitrary_bytes_meet_the_contract(parser: Parser, data: bytes) -> None:
    """Arbitrary bytes are refused with the package error or reproduced."""
    assert_contract(parser, data)


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
@PROPERTY_SETTINGS
@given(position=st.integers(min_value=0), byte=st.integers(0, 255))
def test_single_byte_mutation_meets_the_contract(
    parser: Parser, position: int, byte: int
) -> None:
    """Any single-byte change of a valid document keeps the contract."""
    data = bytearray(parser.valid)
    data[position % len(data)] = byte
    assert_contract(parser, bytes(data))


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
@PROPERTY_SETTINGS
@given(choice=st.integers(min_value=0), new=JSON_VALUES)
def test_leaf_substitution_meets_the_contract(
    parser: Parser, choice: int, new: Any
) -> None:
    """Replacing any field with any JSON value keeps the contract."""
    record = json.loads(parser.valid)
    paths = _leaf_paths(record)
    mutated = _replace(record, paths[choice % len(paths)], new)
    assert_contract(parser, _canonical(mutated))


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
@pytest.mark.parametrize("opening", [b"[", b'{"a":'], ids=["array", "object"])
def test_deep_nesting_is_refused_with_the_package_error(
    parser: Parser, opening: bytes
) -> None:
    """Nesting deeper than the interpreter can follow is a parser error."""
    with pytest.raises(parser.error, match="JSON nesting is too deep"):
        call_on_fixed_stack(parser.parse, opening * 1_000_000)


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
def test_out_of_range_number_is_refused(parser: Parser) -> None:
    """A finite-looking literal that overflows to infinity is refused."""
    record = json.loads(parser.valid)
    for path in _leaf_paths(record):
        text = _canonical(_replace(record, path, 0.5)).replace(b"0.5", b"1e999", 1)
        assert_contract(parser, text)
        with pytest.raises(parser.error):
            parser.parse(text)


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
@pytest.mark.parametrize("digits", [309, 5000])
def test_a_whole_number_beyond_double_precision_is_refused(
    parser: Parser, digits: int
) -> None:
    """Neither the conversion nor the interpreter's limit of digits escapes."""
    record = json.loads(parser.valid)
    for path in _leaf_paths(record):
        text = _canonical(_replace(record, path, 0.5))
        text = text.replace(b"0.5", b"9" * digits, 1)
        with pytest.raises(parser.error, match="whole number beyond double precision"):
            parser.parse(text)


@pytest.mark.parametrize(
    "parser",
    [parser for parser in PARSERS if parser.name != "envelope"],
    ids=lambda parser: parser.name,
)
def test_a_real_field_refuses_a_whole_number_no_double_holds(parser: Parser) -> None:
    """A record may hold any Python integer; an envelope has no real field."""
    record = json.loads(parser.valid)
    seen = 0
    for path in _leaf_paths(record):
        value: Any = record
        for step in path:
            value = value[step]
        if isinstance(value, float):
            seen += 1
            with pytest.raises(
                parser.error, match=r"must be within the range of double precision$"
            ):
                parser.read(_replace(record, path, 10**400))
    assert seen > 0


def _object_paths(
    value: Any, path: tuple[str | int, ...] = ()
) -> Iterator[tuple[str | int, ...]]:
    """Yield the place of every object of a decoded document."""
    if isinstance(value, dict):
        yield path
        for name, item in value.items():
            yield from _object_paths(item, (*path, name))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _object_paths(item, (*path, index))


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
def test_an_unknown_member_is_refused_in_every_object(parser: Parser) -> None:
    """A misspelt or added member never passes in silence, at any depth."""
    places = list(_object_paths(json.loads(parser.valid)))
    assert places[0] == ()
    for place in places:
        record = json.loads(parser.valid)
        target = record
        for step in place:
            target = target[step]
        target["unknown_member"] = 1
        with pytest.raises(parser.error, match="unknown_member"):
            parser.read(record)
        with pytest.raises(parser.error):
            parser.parse(_canonical(record))


def _declared(value: Any) -> Iterator[Any]:
    """Yield a parsed object and every object that it holds."""
    if is_dataclass(value):
        yield value
        for field in fields(value):
            yield from _declared(getattr(value, field.name))
    elif isinstance(value, tuple):
        for item in value:
            yield from _declared(item)


@pytest.mark.parametrize("parser", PARSERS, ids=lambda parser: parser.name)
def test_an_object_refuses_what_its_document_could_not_carry(parser: Parser) -> None:
    """A truth value is no number and a count has no fraction."""
    numbers = 0
    for owner in _declared(parser.parse(parser.valid)):
        hints = get_type_hints(type(owner))
        for field in fields(owner):
            kinds = {hints[field.name], *get_args(hints[field.name])}
            if int in kinds:
                wrong: tuple[object, ...] = (True, False, 1.0, 2.5)
            elif float in kinds:
                wrong = (True, False)
            else:
                continue
            numbers += 1
            for value in wrong:
                with pytest.raises(parser.error, match=rf"(^|\.){field.name}: "):
                    replace(owner, **{field.name: value})
    assert numbers > 0 or parser.name == "envelope"
