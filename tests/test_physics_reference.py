# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — Python floor against the reference values

"""The Python floor meets the values of the published equations.

The table is the one that the native crate reads. It comes from
``tools/make_physics_reference.py``, which evaluates the equations a second
time with sixty decimal digits and imports nothing of the package.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import astuple
from pathlib import Path

import pytest
from make_physics_reference import CASES, PI, TABLE, main, table

from physics_fixtures import configuration
from scpn_mirror_core.physics import (
    adiabaticity,
    collision_times,
    confinement_scalings,
    flr_criterion,
    ion_gyromotion,
    loss_boundary,
    mirror_ratio,
    tandem_confinement,
)

ROOT = Path(__file__).resolve().parents[1]
EPSILON = 2.0**-52
Output = float | bool | None


def _effective_ratio(vacuum_ratio: float, beta: float) -> tuple[Output, ...]:
    device = configuration(b_max_t=vacuum_ratio, b_min_t=1.0)
    return (mirror_ratio(device, beta).effective_ratio,)


def _loss_boundary(*inputs: float) -> tuple[Output, ...]:
    found = loss_boundary(*inputs)
    return (
        found.potential_factor,
        found.sine_squared,
        found.isotropic_fraction,
        found.fully_confined,
        found.no_trapped_region,
    )


def _collision_times(*inputs: float) -> tuple[Output, ...]:
    return astuple(collision_times(*inputs))


def _confinement_scalings(*inputs: float) -> tuple[Output, ...]:
    found = confinement_scalings(*inputs, collisional_regime=False)
    return (
        found.log10_mirror_ratio,
        found.classical_time_s,
        found.sound_speed_m_s,
        found.gas_dynamic_time_s,
        found.gas_dynamic_printed_time_s,
    )


def _flr_criterion(*inputs: float) -> tuple[Output, ...]:
    return astuple(flr_criterion(*inputs))


def _adiabaticity(*inputs: float) -> tuple[Output, ...]:
    return astuple(adiabaticity(*inputs))


def _tandem_confinement(*inputs: float) -> tuple[Output, ...]:
    return astuple(tandem_confinement(*inputs))


FLOOR: dict[str, Callable[..., tuple[Output, ...]]] = {
    "effective_ratio": _effective_ratio,
    "loss_boundary": _loss_boundary,
    "collision_times": _collision_times,
    "confinement_scalings": _confinement_scalings,
    "flr_criterion": _flr_criterion,
    "adiabaticity": _adiabaticity,
    "tandem_confinement": _tandem_confinement,
}
LINES = [
    line
    for line in (ROOT / TABLE).read_text(encoding="utf-8").splitlines()
    if not line.startswith("#")
]


@pytest.mark.parametrize("line", LINES)
def test_the_floor_meets_the_published_equation(line: str) -> None:
    """Every output lies within sixteen units in the last place of the table."""
    left, right = line.split(" = ")
    function, *inputs = left.split(" ")
    outputs = FLOOR[function](*(float(one) for one in inputs))
    expected = right.split(" ")
    assert len(outputs) == len(expected)
    for output, word in zip(outputs, expected, strict=True):
        if isinstance(output, bool) or output is None:
            assert str(output).lower() == word
        else:
            assert math.isclose(output, float(word), rel_tol=16 * EPSILON)


def test_every_threshold_excludes_its_own_value() -> None:
    """Two is not stabilised, ten not adiabatic, zero has no hole, one no trapping."""
    _, _, gyroradius = ion_gyromotion(25.0, 2.0, 1.0, 0.86)
    criterion = flr_criterion(1.0, 1.0 / gyroradius, 25.0, 2.0, 1.0, 0.86)
    assert criterion.critical_mode_number == 2.0
    assert not criterion.m2_stabilised
    fast = adiabaticity(10.0 * gyroradius, 1.0, 25.0, 2.0, 1.0, 0.86)
    assert fast.alpha == 10.0
    assert fast.adiabatic is False
    hole = tandem_confinement(
        1.0, 5.0e20, 1.0e20, 5.0, 10.0, 2.5, 1.0, 0.86, 10.0, 0.2, 30.0, 0.0
    )
    assert hole.hole_denominator == 0.0
    assert hole.ambipolar_hole_energy_kev is None
    boundary = loss_boundary(2.0, 1.0, 5.0, 5.0)
    assert boundary.sine_squared == 1.0
    assert boundary.no_trapped_region


def test_the_table_is_the_one_of_the_equations(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The tracked table is current; a changed or missing one is refused."""
    assert float(PI) == math.pi
    assert len(LINES) == len(CASES)
    assert main(["--check", "--root", str(ROOT)]) == 0
    (tmp_path / TABLE).parent.mkdir(parents=True)
    assert main(["--check", "--root", str(tmp_path)]) == 1
    assert "write it again" in capsys.readouterr().err
    assert main(["--root", str(tmp_path)]) == 0
    assert (tmp_path / TABLE).read_text(encoding="utf-8") == table()
    (tmp_path / TABLE).write_text(table().replace("true", "false"), encoding="utf-8")
    assert main(["--check", "--root", str(tmp_path)]) == 1
