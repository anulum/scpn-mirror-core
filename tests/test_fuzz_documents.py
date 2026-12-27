# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — tests of the fuzzer's seeds and changes

"""The fuzzer starts from valid documents and its changes reach every parser.

A fuzzer that stays in front of the first check of a parser ends without an error,
so this module shows without the fuzzer how far the changes get.
"""

from __future__ import annotations

import pytest
from documents import PARSERS, SEEDS, change_document, check_every_parser
from test_configuration import synthetic_configuration

from geometry_fixtures import reference_geometry
from observability_fixtures import synthetic_plan

CHANGES = 3_000


def drop_the_first_byte(data: bytes, max_size: int) -> bytes:
    """Stand for the byte mutation, which belongs to the fuzzer."""
    return data[1 : max_size + 1]


@pytest.mark.parametrize("name", sorted(PARSERS))
def test_each_seed_belongs_to_one_parser(name: str) -> None:
    """A seed is accepted by the parser it is named after and by no other."""
    assert check_every_parser(SEEDS[name]) == [name]


def test_the_seeds_are_the_documents_of_the_other_tests() -> None:
    """A change of a document format needs a new seed."""
    assert SEEDS["configuration"] == synthetic_configuration().canonical_bytes()
    assert SEEDS["geometry"] == reference_geometry().canonical_bytes()
    assert SEEDS["plan"] == synthetic_plan().canonical_bytes()


def test_the_changes_reach_every_parser() -> None:
    """Each parser accepts some changes and refuses others for many reasons."""
    seeds = list(SEEDS.values())
    accepted = dict.fromkeys(PARSERS, 0)
    refusals: dict[str, set[str]] = {name: set() for name in PARSERS}
    for number in range(CHANGES):
        data = change_document(
            seeds[number % len(seeds)], 65_536, number, drop_the_first_byte
        )
        for name in check_every_parser(data):
            accepted[name] += data != SEEDS[name]
        for name, (parse, refusal) in PARSERS.items():
            try:
                parse(data)
            except refusal as error:
                refusals[name].add(str(error).partition(":")[0])
    assert min(accepted.values()) > 0, accepted
    assert min(map(len, refusals.values())) >= 10, refusals


def test_a_change_repeats_from_its_seed() -> None:
    """The fuzzer can repeat an input that it reports."""
    for number in range(50):
        first, second = (
            change_document(SEEDS["plan"], 65_536, number, drop_the_first_byte)
            for _ in range(2)
        )
        assert first == second


@pytest.mark.parametrize("data", [b"", b"[]", b"{}", b"\xff", b"[" * 100_000])
def test_an_input_that_is_no_object_is_replaced_by_a_seed(data: bytes) -> None:
    """Bytes without a JSON object lead back to a document or to the byte mutation."""
    results = {
        change_document(data, 65_536, number, drop_the_first_byte)
        for number in range(40)
    }
    assert any(len(result) > 200 for result in results)


def test_a_document_too_deep_to_copy_gives_way_to_the_byte_mutation() -> None:
    """The change of a deeply nested value ends in a result and in no error."""
    data = b'{"a":' + b"[" * 2_000 + b"]" * 2_000 + b"}\n"
    results = [
        change_document(data, 65_536, number, drop_the_first_byte)
        for number in range(60)
    ]
    assert any(result != data[1:] for result in results)
    assert results.count(data[1:]) > 60 / 8 * 2


def test_no_change_exceeds_the_limit() -> None:
    """A document that grows too long gives way to the byte mutation."""
    for number in range(200):
        assert (
            len(change_document(SEEDS["plan"], 300, number, drop_the_first_byte)) <= 300
        )
