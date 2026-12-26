# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — coverage-guided fuzzing of the public parsers

"""Feed changed documents to the four public parsers until libFuzzer ends the run.

``python fuzz/fuzz_documents.py -max_total_time=60 FOLDER fuzz/seeds`` starts from the
seeds and keeps the inputs that reach new code in FOLDER. An exception that is not a
parser's own refusal ends the run and leaves the input in a file ``crash-*``; the same
command with that file instead of the folders repeats it.
"""

from __future__ import annotations

import sys

import atheris

with atheris.instrument_imports(include=["scpn_mirror_core"]):
    from documents import change_document, check_every_parser

MAX_BYTES = 65_536
"""The most bytes of an input. The seeds have between 0.3 and 6.4 KiB."""


def consume(data: bytes) -> None:
    """Hold every parser to its contract on one input.

    Parameters
    ----------
    data
        The input of the fuzzer.
    """
    check_every_parser(data)


def change(data: bytes, max_size: int, seed: int) -> bytes:
    """Change one input for the fuzzer.

    Parameters
    ----------
    data
        The input to change.
    max_size
        The most bytes that the result may have.
    seed
        What decides the change.

    Returns
    -------
    bytes
        The changed input.
    """
    return change_document(data, max_size, seed, atheris.Mutate)


if __name__ == "__main__":
    limits = [f"-max_len={MAX_BYTES}", "-len_control=0"]
    atheris.Setup([sys.argv[0], *limits, *sys.argv[1:]], consume, custom_mutator=change)
    atheris.Fuzz()
