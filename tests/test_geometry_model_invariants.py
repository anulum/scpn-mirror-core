# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — device 3D model build-invariant tests

"""The fail-closed gate of the model build, one refusal at a time.

The model tests cover the product; this file covers the gate. Each case
violates exactly one invariant and asserts the refusal names the field or
the section responsible, so a caller can act on the message rather than
guess. Every aperture refusal is placed so that only the section under
test is violated and the sections checked before it still clear. All
values are synthetic.
"""

from __future__ import annotations

import dataclasses
import math

import pytest

from geometry_fixtures import (
    REFERENCE_MIDPLANE_PLASMA_RADIUS_M,
    reference_configuration,
    reference_field_profile,
    reference_geometry,
)
from scpn_mirror_core.configuration import DeviceConfiguration
from scpn_mirror_core.errors import DeviceGeometryError
from scpn_mirror_core.geometry import (
    DeviceGeometry,
    DeviceModel3D,
    FieldProfile,
    axial_stations,
    build_device_model,
)
from scpn_mirror_core.parameters import CellLayout, MirrorField


def build(
    configuration: DeviceConfiguration | None = None,
    geometry: DeviceGeometry | None = None,
    radius: float | None = None,
    profile: FieldProfile | None = None,
    segments: int = 8,
) -> DeviceModel3D:
    """Build the reference model with the named parts replaced.

    Every parameter is typed rather than collected into a mapping, so the
    helper needs no type-checker suppression: a suppression here would
    hide exactly the argument mistakes these tests exist to catch.

    Parameters
    ----------
    configuration
        Device configuration; ``None`` keeps the reference one.
    geometry
        Device geometry; ``None`` keeps the reference one.
    radius
        Plasma radius at the midplane; ``None`` keeps the reference one.
    profile
        Axial field samples; ``None`` keeps the reference ones.
    segments
        Segment count of the tessellation.

    Returns
    -------
    DeviceModel3D
        The built model, when the overridden design is accepted.
    """
    return build_device_model(
        reference_configuration() if configuration is None else configuration,
        reference_geometry() if geometry is None else geometry,
        REFERENCE_MIDPLANE_PLASMA_RADIUS_M if radius is None else radius,
        reference_field_profile() if profile is None else profile,
        segments,
    )


@pytest.mark.parametrize("segments", [0, 4, 20, 7])
def test_the_segment_rule_is_checked_first(segments: int) -> None:
    """An invalid segment count is refused before anything is built."""
    with pytest.raises(DeviceGeometryError, match=r"^segments: must be .*got "):
        build(segments=segments)


@pytest.mark.parametrize("radius", [0.0, -0.001, math.nan, math.inf])
def test_the_midplane_radius_must_be_finite_and_positive(radius: float) -> None:
    """A non-finite or non-positive column radius fails closed."""
    with pytest.raises(DeviceGeometryError, match="midplane_plasma_radius_m"):
        build(radius=radius)


def test_a_cell_no_longer_than_a_mirror_coil_is_refused() -> None:
    """The vessel spans between the coils, so the cell has to be longer."""
    configuration = dataclasses.replace(
        reference_configuration(),
        layout=CellLayout(central_cell_length_m=0.4, end_plug_cell_count=0),
    )
    with pytest.raises(DeviceGeometryError, match="central_cell_length_m"):
        build(configuration=configuration)


def test_central_cell_coils_that_would_cross_the_midplane_are_refused() -> None:
    """Two coils at an offset under half their length would intersect."""
    geometry = dataclasses.replace(reference_geometry(), central_cell_coil_offset_m=0.1)
    with pytest.raises(DeviceGeometryError, match="central_cell_coil_offset_m"):
        build(geometry=geometry)


def test_central_cell_coils_that_would_touch_at_the_midplane_are_refused() -> None:
    """An offset of exactly half the length leaves no gap between the coils."""
    reference = reference_geometry()
    geometry = dataclasses.replace(
        reference, central_cell_coil_offset_m=reference.central_cell_coil_length_m / 2
    )
    with pytest.raises(DeviceGeometryError, match="central_cell_coil_offset_m"):
        build(geometry=geometry)


def test_a_central_cell_coil_may_end_where_the_vessel_ends() -> None:
    """The last place inside the cell is still inside it."""
    geometry = dataclasses.replace(
        reference_geometry(), central_cell_coil_offset_m=0.85
    )
    stations = axial_stations(reference_configuration(), geometry)
    assert stations.central_cell_coil_high_m == stations.vessel_end_m == 1.0
    assert len(build(geometry=geometry).meshes) == 10


def test_a_central_cell_coil_outside_the_cell_is_refused() -> None:
    """A trim coil past the vessel end would sit on the mirror coil."""
    geometry = dataclasses.replace(
        reference_geometry(), central_cell_coil_offset_m=0.95
    )
    with pytest.raises(DeviceGeometryError, match="central_cell_coil_offset_m"):
        build(geometry=geometry)


def test_the_field_profile_contract_is_enforced_by_the_build() -> None:
    """A profile the contract refuses never reaches the composition."""
    with pytest.raises(
        DeviceGeometryError, match=r"^field_profile: must carry at least 2 samples"
    ):
        build(profile=((0.0, 0.5),))


def test_a_profile_without_a_midplane_sample_is_refused_by_the_build() -> None:
    """The build needs the field at the plane the declared radius belongs to."""
    profile = tuple(sample for sample in reference_field_profile() if sample[0] != 0.0)
    with pytest.raises(
        DeviceGeometryError, match=r"^field_profile: must carry a sample at z = 0\.0"
    ):
        build(profile=profile)


def test_a_midplane_field_that_contradicts_the_configuration_is_refused() -> None:
    """The declared profile has to agree with the configuration's b_min_t."""
    profile = tuple(
        (height, 0.6 if height == 0.0 else strength)
        for height, strength in reference_field_profile()
    )
    with pytest.raises(DeviceGeometryError, match="b_min_t"):
        build(profile=profile)


def test_a_throat_field_that_contradicts_the_configuration_is_refused() -> None:
    """The largest declared sample has to be the configuration's b_max_t."""
    configuration = dataclasses.replace(
        reference_configuration(), field=MirrorField(b_max_t=9.0, b_min_t=0.5)
    )
    with pytest.raises(DeviceGeometryError, match="b_max_t"):
        build(configuration=configuration)


@pytest.mark.parametrize(("plane", "named"), [(0.0, "b_min_t"), (1.2, "b_max_t")])
def test_the_field_may_differ_by_a_rounding_and_by_no_more(
    plane: float, named: str
) -> None:
    """One part in ten to the thirteen passes, one in ten to the ten does not."""

    def scaled(factor: float) -> FieldProfile:
        return tuple(
            (height, strength * factor if abs(height) == plane else strength)
            for height, strength in reference_field_profile()
        )

    assert len(build(profile=scaled(1.0 + 1.0e-13)).meshes) == 10
    with pytest.raises(DeviceGeometryError, match=named):
        build(profile=scaled(1.0 + 1.0e-10))


def test_a_field_just_below_the_largest_is_not_a_throat_field() -> None:
    """Only a sample that carries the largest field has to sit in a coil."""
    profile = tuple(
        (height, 8.0 * (1.0 - 1.0e-10) if height == 0.6 else strength)
        for height, strength in reference_field_profile()
    )
    assert build(profile=profile).field_profile == profile


@pytest.mark.parametrize("face", ["inboard", "outboard"])
@pytest.mark.parametrize("side", [-1.0, 1.0])
def test_the_largest_field_may_sit_on_a_face_of_a_mirror_coil(
    side: float, face: str
) -> None:
    """Both faces belong to the coil, upstream and downstream."""
    stations = axial_stations(reference_configuration(), reference_geometry())
    plane = side * (stations.vessel_end_m if face == "inboard" else stations.coil_end_m)
    samples = dict(reference_field_profile())
    samples[side * stations.throat_m] = 7.0
    samples[plane] = 8.0
    profile = tuple(sorted(samples.items()))
    assert build(profile=profile).field_profile == profile


def test_a_field_maximum_away_from_a_throat_is_refused() -> None:
    """A maximum inside the central cell is not a throat and is refused."""
    profile = tuple(
        (height, 8.0 if height == 0.6 else strength)
        for height, strength in reference_field_profile()
    )
    with pytest.raises(DeviceGeometryError, match="outside both mirror coils"):
        build(profile=profile)


def test_a_profile_that_stops_short_of_the_throats_is_refused() -> None:
    """A column that never reaches a throat is not the confined column."""
    with pytest.raises(DeviceGeometryError, match="must cover the throats"):
        build(profile=((-1.0, 8.0), (0.0, 0.5), (1.0, 8.0)))


@pytest.mark.parametrize(("low", "high"), [(-1.1, 1.2), (-1.2, 1.1)])
def test_a_profile_that_misses_one_throat_is_refused(low: float, high: float) -> None:
    """Reaching the other throat does not make up for it."""
    with pytest.raises(DeviceGeometryError, match="must cover the throats"):
        build(profile=((low, 8.0), (0.0, 0.5), (high, 8.0)))


def test_a_profile_reaching_past_the_vacuum_envelope_is_refused() -> None:
    """The column cannot pass through an end wall."""
    profile = (
        (-2.5, 0.04),
        *reference_field_profile(),
        (2.5, 0.04),
    )
    with pytest.raises(DeviceGeometryError, match="vacuum envelope"):
        build(profile=profile)


@pytest.mark.parametrize("beyond", [-2.5, 2.5])
def test_a_profile_past_one_end_of_the_envelope_is_refused(beyond: float) -> None:
    """One end wall is enough to stop the column."""
    profile = tuple(sorted((*reference_field_profile(), (beyond, 0.04))))
    with pytest.raises(DeviceGeometryError, match="vacuum envelope"):
        build(profile=profile)


def test_a_profile_may_reach_both_end_walls() -> None:
    """The column may touch the inner faces of the end walls."""
    end = axial_stations(reference_configuration(), reference_geometry()).expander_end_m
    profile = ((-end, 0.04), *reference_field_profile(), (end, 0.04))
    assert build(profile=profile).field_profile == profile


def test_a_tube_wider_than_the_throat_bore_is_refused() -> None:
    """The defining refusal of the family: the column must pass the throat."""
    geometry = dataclasses.replace(
        reference_geometry(), mirror_coil_warm_bore_radius_m=0.02
    )
    with pytest.raises(DeviceGeometryError, match="mirror_coil_upstream"):
        build(geometry=geometry)


def test_a_tube_wider_than_the_vessel_bore_is_refused() -> None:
    """The column has to fit the central-cell vessel it sits in."""
    geometry = dataclasses.replace(
        reference_geometry(), central_cell_vessel_bore_radius_m=0.04
    )
    with pytest.raises(DeviceGeometryError, match="central_cell_vessel"):
        build(geometry=geometry)


def test_a_tube_wider_than_the_tank_bore_is_refused() -> None:
    """The fanned-out column has to fit the tank it expands into."""
    geometry = dataclasses.replace(
        reference_geometry(), expander_tank_bore_radius_m=0.1
    )
    with pytest.raises(DeviceGeometryError, match="expander_tank_upstream"):
        build(geometry=geometry)


def test_the_body_inventory_is_enforced_on_the_record() -> None:
    """A record with the wrong bodies or order is refused."""
    model = build()
    with pytest.raises(DeviceGeometryError, match="bodies must be exactly"):
        dataclasses.replace(model, meshes=model.meshes[::-1])


def test_a_record_with_a_value_that_is_no_number_has_no_bytes() -> None:
    """A model put together by hand cannot give a file that is no JSON."""
    model = dataclasses.replace(build(), midplane_plasma_radius_m=math.nan)
    with pytest.raises(ValueError, match="not JSON compliant"):
        model.canonical_bytes()


def test_a_uniform_field_cannot_be_declared_at_all() -> None:
    """The family forbids the substitute at the configuration, not in prose.

    A column of constant radius would need a field of constant strength,
    and a mirror ratio above one is the defining property the
    configuration validates. So the cylinder this family is not built from
    is unreachable rather than merely discouraged.
    """
    with pytest.raises(ValueError, match="b_max_t"):
        MirrorField(b_max_t=0.5, b_min_t=0.5)
