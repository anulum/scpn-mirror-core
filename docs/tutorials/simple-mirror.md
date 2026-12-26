<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN Mirror Core — tutorial: a simple mirror
-->

# Tutorial: a simple mirror from configuration to record

This page follows one synthetic design through the package: a validated
configuration, its mirror ratios and loss boundaries, and the complete level-0
record with its digest. The numbers describe no real machine. Every example
runs in the test suite, so the output shown is the output of the code.

## Declare the configuration

A configuration names its device class, the two fields, the cell layout and the
registry version that the class identifier comes from.

```pycon
>>> from scpn_mirror_core import (
...     CellLayout,
...     DeviceConfiguration,
...     MirrorField,
...     RegistryBinding,
... )
>>> registry = RegistryBinding(
...     version="1.0.0",
...     digest_sha256="786d9542ce76c56dd7748fa948b17efed6c073525e527ce90e6d5e29a2d00090",
... )
>>> configuration = DeviceConfiguration(
...     identifier="simple_magnetic_mirror",
...     field=MirrorField(b_max_t=10.0, b_min_t=1.0),
...     layout=CellLayout(central_cell_length_m=5.0, end_plug_cell_count=0),
...     collisional_regime=False,
...     registry=registry,
... )
>>> configuration.field.mirror_ratio
10.0
>>> configuration.digest_sha256()
'c52125aad8a20a5012a3a183698e743d4d31f274775d2f4d6a0b1c438c77caab'

```

A value that no mirror can have is refused, and the message names the field:

```pycon
>>> MirrorField(b_max_t=1.0, b_min_t=1.0)
Traceback (most recent call last):
    ...
scpn_mirror_core.errors.DeviceConfigurationError: b_max_t: must be strictly larger than b_min_t (1.0 <= 1.0) — a mirror ratio above one is the defining property of the family

```

A design that is valid but unusual is accepted and reported:

```pycon
>>> from dataclasses import replace
>>> configuration.consistency_report()
()
>>> shallow = replace(configuration, field=MirrorField(b_max_t=1.2, b_min_t=1.0))
>>> for finding in shallow.consistency_report():
...     print(f"{finding.field}: {finding.message.split(';')[0]}")
field.b_max_t: loss-cone fraction 0.592 exceeds one half

```

## Mirror ratio and loss boundaries

The plasma pushes the field out of the midplane, so the mirror ratio grows with
beta. The loss boundary then follows for each species. An electron at 1 keV
does not pass a potential drop of 5 kV; an ion at 25 keV sees a slightly wider
loss cone.

```pycon
>>> from scpn_mirror_core import loss_boundary, mirror_ratio
>>> ratio = mirror_ratio(configuration, midplane_beta=0.36)
>>> ratio.vacuum_ratio, ratio.effective_ratio
(10.0, 12.5)
>>> ions = loss_boundary(
...     ratio.effective_ratio,
...     charge_number=1.0,
...     energy_kev=25.0,
...     potential_drop_kev=5.0,
... )
>>> print(f"{ions.isotropic_fraction:.4f}")
0.0492
>>> electrons = loss_boundary(
...     ratio.effective_ratio,
...     charge_number=-1.0,
...     energy_kev=1.0,
...     potential_drop_kev=5.0,
... )
>>> electrons.fully_confined
True

```

## The complete level-0 record

`level0_physics` evaluates every closed form on the same configuration. The
inputs that the configuration does not hold are declared beside it.

```pycon
>>> from scpn_mirror_core import ModelInputs, level0_physics
>>> inputs = ModelInputs(
...     midplane_beta=0.36,
...     ion_mass_amu=2.0,
...     ion_charge_number=1.0,
...     density_per_m3=3.0e19,
...     electron_temperature_kev=1.0,
...     ion_energy_kev=25.0,
...     plasma_radius_m=0.1,
...     potential_drop_kev=5.0,
...     parallel_velocity_fraction=0.7,
...     field_gradient_scale_length_m=0.5,
... )
>>> record = level0_physics(configuration, inputs)
>>> record.confinement.regime
'classical'
>>> print(f"{record.confinement.regime_time_s:.4f} s")
0.1143 s
>>> record.adiabaticity.adiabatic
True

```

The record is serialised canonically. Its digest identifies the configuration,
the inputs and every result together, and the statements on what the record does
not claim are part of it.

```pycon
>>> record.digest_sha256()
'0ab10b0776c2adf2aaa3241b616db00e66a45f7aac47170d47c8e10086d2e4c7'
>>> record.to_record()["non_claims"][2]
'no fusion power, gain, breakeven or m = 1 stability statement'

```

## Where to go next

- [Architecture](../ARCHITECTURE.md) places the package among its neighbours.
- [Device 3D model contract](../DEVICE_3D_MODEL_CONTRACT.md) continues from the
  same configuration to a closed 3D model of the device.
- [ADR 0005](../adr/0005-level0-device-physics.md) names the source of each
  closed form.
