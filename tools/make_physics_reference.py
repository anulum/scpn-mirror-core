# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — reference values of the level-0 physics from the equations

"""Write the reference values that the Python floor and the native crate must meet.

Every value comes from the published equation, evaluated here a second time with
sixty decimal digits. Nothing of the package is imported, so an error in a
formula of the package does not reach the table. An input is the exact double
that the kernels receive, so the only difference left between a kernel and the
table is the rounding of the kernel itself.

Usage: ``make_physics_reference.py [--check]``. Without the option the table is
written; with it the command fails when the tracked table differs.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Callable
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Final

TABLE: Final = Path("rust/tests/physics_reference.txt")
DIGITS: Final = Context(prec=60)
HEADER: Final = """\
# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — reference values of the level-0 physics
#
# Written by tools/make_physics_reference.py from the published equations with
# sixty decimal digits. One line holds: function, inputs, =, outputs.
# The lines of steps_between hold two numbers and how many binary64 values lie
# from one to the other; both readers check their measure of distance on them.
"""

PI: Final = Decimal("3.14159265358979323846264338327950288419716939937510582097494459")
ELEMENTARY_CHARGE_C: Final = Decimal("1.602176634e-19")
ATOMIC_MASS_KG: Final = Decimal("1.66053906660e-27")
with localcontext(DIGITS):  # the caller may work with fewer digits
    KILOELECTRONVOLT_J: Final = ELEMENTARY_CHARGE_C * 1000

type Value = Decimal | bool | None


def effective_ratio(vacuum_ratio: Decimal, beta: Decimal) -> tuple[Value, ...]:
    """Return the mirror ratio in the diamagnetic well.

    Parameters
    ----------
    vacuum_ratio
        Ratio of the vacuum fields.
    beta
        Midplane beta.

    Returns
    -------
    tuple[Value, ...]
        The one ratio ``R / sqrt(1 - beta)``.
    """
    return (vacuum_ratio / (1 - beta).sqrt(),)


def loss_boundary(
    ratio: Decimal, charge: Decimal, energy: Decimal, drop: Decimal
) -> tuple[Value, ...]:
    """Return the loss boundary of one species behind a potential drop.

    Parameters
    ----------
    ratio
        Effective mirror ratio.
    charge
        Charge number with its sign.
    energy
        Energy in keV.
    drop
        Potential drop in kV.

    Returns
    -------
    tuple[Value, ...]
        Potential factor, squared sine of the boundary, isotropic lost fraction,
        whether every pitch is confined, whether no pitch is.
    """
    factor = 1 + charge * drop / energy
    if factor <= 0:
        return factor, Decimal(0), Decimal(0), True, False
    squared = factor / ratio
    if squared >= 1:
        return factor, squared, Decimal(1), False, True
    return factor, squared, 1 - (1 - squared).sqrt(), False, False


def collision_times(
    density: Decimal, electron_kev: Decimal, ion_kev: Decimal, mass: Decimal, z: Decimal
) -> tuple[Value, ...]:
    """Return the collisional times of Endrizzi et al. 2023, eqs. 3.1 to 3.3.

    Parameters
    ----------
    density
        Density per cubic metre.
    electron_kev
        Electron temperature in keV.
    ion_kev
        Ion energy in keV.
    mass
        Ion mass in atomic mass units.
    z
        Ion charge number.

    Returns
    -------
    tuple[Value, ...]
        Density in 1e20 per cubic metre, slowing-down, ion and electron
        scattering time in seconds, and the electron temperature in keV at which
        the first two times are equal.
    """
    unit = density / Decimal("1e20")
    return (
        unit,
        5 * _three_halves(electron_kev) * mass / (z**2 * unit) / 1000,
        _three_halves(ion_kev) * mass / (8 * z**2 * unit) / 1000,
        Decimal("5.8") * _three_halves(electron_kev) / unit / 1_000_000,
        ion_kev / (Decimal(40).ln() * 2 / 3).exp(),
    )


def confinement_scalings(
    ratio: Decimal,
    half_length: Decimal,
    density: Decimal,
    electron_kev: Decimal,
    ion_kev: Decimal,
    mass: Decimal,
) -> tuple[Value, ...]:
    """Return both confinement scalings of Endrizzi et al. 2023, eqs. 3.4 and 3.5.

    Parameters
    ----------
    ratio
        Effective mirror ratio.
    half_length
        Plasma half length in metres.
    density
        Density per cubic metre.
    electron_kev
        Electron temperature in keV.
    ion_kev
        Ion energy in keV.
    mass
        Ion mass in atomic mass units.

    Returns
    -------
    tuple[Value, ...]
        Decimal logarithm of the ratio, classical time, sound speed, gas-dynamic
        time and the same time with the printed coefficient.
    """
    unit = density / Decimal("1e20")
    logarithm = ratio.log10()
    sound = (electron_kev * KILOELECTRONVOLT_J / (mass * ATOMIC_MASS_KG)).sqrt()
    return (
        logarithm,
        250 * _three_halves(ion_kev / 100) * logarithm / unit / 1000,
        sound,
        ratio * half_length / sound,
        Decimal("5.2") * ratio * half_length / electron_kev.sqrt() / 1_000_000,
    )


def flr_criterion(
    radius: Decimal,
    half_length: Decimal,
    ion_kev: Decimal,
    mass: Decimal,
    z: Decimal,
    field: Decimal,
) -> tuple[Value, ...]:
    """Return the interchange criterion of Endrizzi et al. 2023, eq. 3.7.

    Parameters
    ----------
    radius
        Plasma radius in metres.
    half_length
        Plasma half length in metres.
    ion_kev
        Ion energy in keV.
    mass
        Ion mass in atomic mass units.
    z
        Ion charge number.
    field
        Magnetic field in tesla.

    Returns
    -------
    tuple[Value, ...]
        Ion speed, cyclotron frequency, gyroradius, critical mode number and
        whether the mode number two is stabilised.
    """
    speed, frequency = _gyromotion(ion_kev, mass, z, field)
    critical = 2 * radius**2 * frequency / (half_length * speed)
    return speed, frequency, speed / frequency, critical, critical < 2


def adiabaticity(
    scale_length: Decimal,
    fraction: Decimal,
    ion_kev: Decimal,
    mass: Decimal,
    z: Decimal,
    field: Decimal,
) -> tuple[Value, ...]:
    """Return the fast-ion adiabaticity of Endrizzi et al. 2023, section 3.6.

    Parameters
    ----------
    scale_length
        Scale length of the field gradient in metres.
    fraction
        Parallel share of the speed.
    ion_kev
        Ion energy in keV.
    mass
        Ion mass in atomic mass units.
    z
        Ion charge number.
    field
        Magnetic field in tesla.

    Returns
    -------
    tuple[Value, ...]
        Parallel speed, parallel gyroradius, their adiabaticity parameter and
        whether it exceeds ten. The last three have no value without parallel
        motion.
    """
    speed, frequency = _gyromotion(ion_kev, mass, z, field)
    if fraction == 0:
        return Decimal(0), None, None, None
    parallel = fraction * speed
    alpha = scale_length * frequency / parallel
    return parallel, parallel / frequency, alpha, alpha > 10


def tandem_confinement(
    ratio: Decimal,
    plug_density: Decimal,
    central_density: Decimal,
    electron_kev: Decimal,
    ion_kev: Decimal,
    mass: Decimal,
    z: Decimal,
    field: Decimal,
    length: Decimal,
    radius: Decimal,
    electron_potential: Decimal,
    fraction: Decimal,
) -> tuple[Value, ...]:
    """Return the tandem confinement of Frank et al. 2025, eqs. 3.2 to 3.7 and 4.3.

    Parameters
    ----------
    ratio
        Effective mirror ratio of the central cell.
    plug_density
        Plug density per cubic metre.
    central_density
        Central density per cubic metre.
    electron_kev
        Electron temperature in keV.
    ion_kev
        Central ion temperature in keV.
    mass
        Ion mass in atomic mass units.
    z
        Ion charge number.
    field
        Central magnetic field in tesla.
    length
        Length of the central cell in metres.
    radius
        Plasma radius in metres.
    electron_potential
        Electron-confining potential of the plug in keV.
    fraction
        Parallel share of the speed of the injected ions.

    Returns
    -------
    tuple[Value, ...]
        Ion-confining potential and its ratio to the temperature, Pastukhov
        function, ion scattering, Pastukhov and trapping time with the thermal
        speed between them, gyroradius, radial and combined time, denominator of
        the ambipolar hole and its energy, which has no value unless the
        denominator is positive.
    """
    potential = electron_kev * (plug_density / central_density).ln()
    x = potential / ion_kev
    root = (1 + 1 / ratio).sqrt()
    function = root * ((root + 1) / (root - 1)).ln()
    scattering = _three_halves(ion_kev) * mass / (8 * z**2) / 1000
    scattering *= Decimal("1e20") / central_density
    pastukhov = PI.sqrt() / 2 * scattering * x * x.exp() * function
    pastukhov /= 1 + 1 / (2 * x) - 1 / (4 * x**2)
    mass_kg = mass * ATOMIC_MASS_KG
    thermal = (ion_kev * KILOELECTRONVOLT_J / (2 * mass_kg)).sqrt()
    trapping = PI.sqrt() * ratio * length / thermal * x.exp()
    gyroradius = thermal * mass_kg / (z * ELEMENTARY_CHARGE_C * field)
    radial = (radius / gyroradius) ** 2 * scattering / 4
    combined = (pastukhov + trapping) * radial / (pastukhov + trapping + radial)
    denominator = ratio * (1 - fraction**2) - 1
    return (
        potential,
        x,
        function,
        scattering,
        pastukhov,
        thermal,
        trapping,
        gyroradius,
        radial,
        combined,
        denominator,
        electron_potential / denominator if denominator > 0 else None,
    )


def _three_halves(x: Decimal) -> Decimal:
    """Return ``x`` to the power three halves."""
    return (x**3).sqrt()


def _gyromotion(
    ion_kev: Decimal, mass: Decimal, z: Decimal, field: Decimal
) -> tuple[Decimal, Decimal]:
    """Return speed and cyclotron frequency of an ion."""
    mass_kg = mass * ATOMIC_MASS_KG
    speed = (2 * ion_kev * KILOELECTRONVOLT_J / mass_kg).sqrt()
    return speed, z * ELEMENTARY_CHARGE_C * field / mass_kg


CASES: Final[tuple[tuple[Callable[..., tuple[Value, ...]], tuple[float, ...]], ...]] = (
    (effective_ratio, (19.767, 0.3)),
    (effective_ratio, (3.5, 0.0)),
    (loss_boundary, (19.767, 1.0, 25.0, 5.5)),
    (loss_boundary, (7.25, -2.0, 25.0, 5.5)),
    (loss_boundary, (7.25, -1.0, 2.5, 5.5)),
    (loss_boundary, (1.5, 1.0, 2.5, 5.5)),
    (loss_boundary, (1.5, 1.0, 5.0, 5.5)),
    (collision_times, (3.0e19, 1.25, 25.0, 2.5, 1.0)),
    (collision_times, (2.5e20, 0.7, 60.0, 4.0, 2.0)),
    (confinement_scalings, (19.767, 1.5, 3.0e19, 1.25, 25.0, 2.5)),
    (confinement_scalings, (3.5, 12.0, 2.5e20, 0.7, 60.0, 4.0)),
    (flr_criterion, (0.11, 1.5, 25.0, 2.5, 1.0, 0.86)),
    (flr_criterion, (0.35, 0.75, 60.0, 4.0, 2.0, 3.2)),
    (adiabaticity, (0.2, 0.6, 25.0, 2.5, 1.0, 0.86)),
    (adiabaticity, (1.75, 0.3, 60.0, 4.0, 2.0, 3.2)),
    (adiabaticity, (1.75, 0.0, 60.0, 4.0, 2.0, 3.2)),
    (
        tandem_confinement,
        (20.5, 5.0e20, 1.5e20, 5.5, 10.0, 2.5, 1.0, 0.86, 10.5, 0.21, 30.0, 0.7),
    ),
    (
        tandem_confinement,
        (6.25, 9.0e19, 3.5e19, 12.0, 7.0, 4.0, 2.0, 3.2, 45.0, 0.35, 41.0, 0.3),
    ),
    (
        tandem_confinement,
        (1.5, 9.0e19, 3.5e19, 12.0, 7.0, 4.0, 2.0, 3.2, 45.0, 0.35, 41.0, 0.7),
    ),
    (
        tandem_confinement,
        (2.5, 9.0e19, 3.5e19, 12.0, 7.0, 4.0, 2.0, 3.2, 45.0, 0.35, 41.0, 0.7),
    ),
)


DISTANCES: Final = (
    (1.0, math.inf, 0),
    (3.5, math.inf, 16),
    (3.5, math.inf, 17),
    (3.5, -math.inf, 16),
    (-3.5, math.inf, 17),
    (2.0, -math.inf, 16),
    (float.fromhex("0x1.7ffffffffffffp+0"), math.inf, 24),
    (1e-323, -math.inf, 5),
)
"""Start, direction and number of steps, also over a power of two and over zero."""


def table() -> str:
    """Return the text of the reference table.

    Returns
    -------
    str
        Header, one line for each case and one for each distance.
    """
    lines = [HEADER]
    with localcontext(DIGITS):
        for function, inputs in CASES:
            outputs = function(*(Decimal(one) for one in inputs))
            row = [function.__name__, *(repr(one) for one in inputs), "="]
            lines.append(" ".join([*row, *(_written(one) for one in outputs)]) + "\n")
    for start, direction, steps in DISTANCES:
        end = math.nextafter(start, direction, steps=steps)
        lines.append(f"steps_between {start!r} {end!r} = {steps}\n")
    return "".join(lines)


def _written(value: Value) -> str:
    """Return one output as the table holds it."""
    if isinstance(value, Decimal):
        return repr(float(value))
    return str(value).lower()


def main(arguments: list[str] | None = None) -> int:
    """Write the table, or compare it with the tracked one.

    Parameters
    ----------
    arguments
        Command line without the program name; the process arguments by default.

    Returns
    -------
    int
        Zero on success, one when the tracked table differs.
    """
    parser = argparse.ArgumentParser(description="reference values of the physics")
    parser.add_argument("--check", action="store_true", help="only compare")
    parser.add_argument("--root", type=Path, default=Path(), help="repository root")
    options = parser.parse_args(arguments)
    path = options.root / TABLE
    text = table()
    if not options.check:
        path.write_text(text, encoding="utf-8")
        sys.stdout.write(f"wrote {TABLE}\n")
        return 0
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        sys.stdout.write(f"{TABLE} is current\n")
        return 0
    sys.stderr.write(f"{TABLE} differs from the equations, write it again\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
