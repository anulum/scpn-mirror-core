# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — report diagnostic tests

"""The review report and the ranges it flags.

The report advises; it does not refuse. Each flag names the quantity, the
range it fell outside, and the channel it came from.

All plans in this module are synthetic fixtures; none describes any real
diagnostic, measurement, or facility.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from observability_fixtures import (
    CLOCK_RELATIONS,
    CLOCK_TOPOLOGY,
    DIRECT_BINDINGS,
    REFERENCE_FRAMES,
    REFERENCE_TRANSFORMATIONS,
    SIGNALS_CH_DRIVE_REFERENCE,
    SIGNALS_CH_FLUTE_PROBE_ARRAY,
    channel_diamagnetic,
    channel_drive_reference,
    channel_end_loss,
    channel_flute_probes,
    channel_oscillator,
    clock_facility,
    clock_shot,
    clock_simulation,
    derived_channel,
    plan_with,
    synthetic_plan,
)
from scpn_mirror_core.observability import (
    CATALOGUE_BINDING,
    ClockKind,
    ClockModel,
    DiagnosticChannelPlan,
    DiagnosticPlan,
    SemanticCarrier,
    SignalRole,
)


def test_report_flags_cyclic_array_without_amplitude_signal() -> None:
    """A multi-element cyclic array without an amplitude signal draws the advisory."""
    channel = derived_channel(
        signals=tuple(
            signal
            for signal in SIGNALS_CH_FLUTE_PROBE_ARRAY
            if signal.role is not SignalRole.AMPLITUDE
        )
    )
    plan = plan_with(
        channels=tuple(
            channel if entry.identifier == channel.identifier else entry
            for entry in synthetic_plan().channels
        )
    )
    findings = plan.consistency_report()
    assert len(findings) == 1
    assert findings[0].field == "channels[ch_flute_probe_array].signals"
    assert "amplitude" in findings[0].message


def test_report_flags_band_outside_typical_range() -> None:
    """An interchange band above 100 kHz draws the cited advisory."""
    channel = derived_channel(sample_rate_hz=2.0e7, max_signal_frequency_hz=5.0e6)
    plan = DiagnosticPlan(
        identifier="mirror_reference_plan",
        binding=CATALOGUE_BINDING,
        clocks=(clock_facility(), clock_shot(), clock_simulation()),
        frames=REFERENCE_FRAMES,
        clock_relations=CLOCK_RELATIONS,
        frame_transformations=REFERENCE_TRANSFORMATIONS,
        clock_topology=CLOCK_TOPOLOGY,
        channels=(
            channel_diamagnetic(),
            channel_drive_reference(),
            channel_end_loss(),
            channel,
            channel_oscillator(),
        ),
        deferrals=(),
    )
    findings = plan.consistency_report()
    assert len(findings) == 1
    assert findings[0].field == "channels[ch_flute_probe_array].max_signal_frequency_hz"
    assert "declared interchange/flute design band" in findings[0].message
    assert "Post" not in findings[0].message


def test_report_flags_drive_outside_heating_range() -> None:
    """A drive frequency below 1 MHz draws the cited advisory."""
    channel = DiagnosticChannelPlan(
        identifier="ch_drive_reference",
        candidate_id="open.drive_reference",
        carrier=SemanticCarrier.CYCLIC_PHASE,
        clock_identifier="clk_facility",
        sample_rate_hz=2.0e8,
        max_signal_frequency_hz=1.0e3,
        timing_uncertainty_s=None,
        acquisition_start_s=0.0,
        acquisition_duration_s=5.0,
        element_count=1,
        evidence_bindings=dict(DIRECT_BINDINGS),
        signals=SIGNALS_CH_DRIVE_REFERENCE,
        synthetic=True,
    )
    plan = DiagnosticPlan(
        identifier="mirror_reference_plan",
        binding=CATALOGUE_BINDING,
        clocks=(clock_facility(), clock_shot(), clock_simulation()),
        frames=REFERENCE_FRAMES,
        clock_relations=CLOCK_RELATIONS,
        frame_transformations=REFERENCE_TRANSFORMATIONS,
        clock_topology=CLOCK_TOPOLOGY,
        channels=(
            channel_diamagnetic(),
            channel,
            channel_end_loss(),
            channel_flute_probes(),
            channel_oscillator(),
        ),
        deferrals=(),
    )
    findings = plan.consistency_report()
    assert len(findings) == 1
    assert findings[0].field == "channels[ch_drive_reference].max_signal_frequency_hz"
    assert "declared ICRF-to-ECRH drive design band" in findings[0].message
    assert "Post" not in findings[0].message


def test_report_flags_clock_coarser_than_sampling() -> None:
    """A clock that cannot separate samples draws the advisory."""
    clock = ClockModel(
        identifier="clk_shot",
        kind=ClockKind.SHOT_EVENT_EPOCH,
        epoch="plasma build-up trigger t0",
        resolution_s=1.0e-2,
        uncertainty_s=1.0e-6,
    )
    plan = DiagnosticPlan(
        identifier="mirror_partial_plan",
        binding=CATALOGUE_BINDING,
        clocks=(clock_facility(), clock, clock_simulation()),
        frames=REFERENCE_FRAMES,
        clock_relations=CLOCK_RELATIONS,
        frame_transformations=REFERENCE_TRANSFORMATIONS,
        clock_topology=CLOCK_TOPOLOGY,
        channels=(
            channel_diamagnetic(),
            channel_drive_reference(),
            channel_flute_probes(),
            channel_oscillator(),
        ),
        deferrals=(),
    )
    findings = plan.consistency_report()
    assert len(findings) == 1
    assert findings[0].field == "channels[ch_diamagnetic_loop].sample_rate_hz"
    assert "cannot distinguish" in findings[0].message


def test_report_flags_window_beyond_device_ceiling() -> None:
    """An acquisition window beyond the device scale draws the advisory."""
    channel = derived_channel(acquisition_duration_s=100.0)
    plan = synthetic_plan()
    plan = DiagnosticPlan(
        identifier=plan.identifier,
        binding=plan.binding,
        clocks=plan.clocks,
        frames=plan.frames,
        clock_relations=plan.clock_relations,
        frame_transformations=REFERENCE_TRANSFORMATIONS,
        clock_topology=CLOCK_TOPOLOGY,
        channels=tuple(
            channel if entry.identifier == channel.identifier else entry
            for entry in plan.channels
        ),
        deferrals=plan.deferrals,
    )
    findings = plan.consistency_report()
    assert len(findings) == 1
    assert findings[0].field == "channels[ch_flute_probe_array].acquisition_duration_s"
    assert "acquisition window" in findings[0].message
    assert "declared 10 s" in findings[0].message


def test_report_flags_array_size_outside_common_range() -> None:
    """A two-element array below the common range draws the advisory."""
    channel = derived_channel(element_count=2)
    plan = synthetic_plan()
    plan = DiagnosticPlan(
        identifier=plan.identifier,
        binding=plan.binding,
        clocks=plan.clocks,
        frames=plan.frames,
        clock_relations=plan.clock_relations,
        frame_transformations=REFERENCE_TRANSFORMATIONS,
        clock_topology=CLOCK_TOPOLOGY,
        channels=tuple(
            channel if entry.identifier == channel.identifier else entry
            for entry in plan.channels
        ),
        deferrals=plan.deferrals,
    )
    findings = plan.consistency_report()
    assert len(findings) == 1
    assert findings[0].field == "channels[ch_flute_probe_array].element_count"
    assert "array size" in findings[0].message


def report_with(channel: DiagnosticChannelPlan) -> list[str]:
    """Return the fields the report names when one channel takes another's place."""
    channels = tuple(
        channel if entry.identifier == channel.identifier else entry
        for entry in synthetic_plan().channels
    )
    findings = plan_with(channels=channels).consistency_report()
    return [finding.field.rpartition(".")[2] for finding in findings]


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"max_signal_frequency_hz": 1.0e2}, []),
        ({"max_signal_frequency_hz": 99.0}, ["max_signal_frequency_hz"]),
        ({"max_signal_frequency_hz": 1.0e5}, []),
        ({"max_signal_frequency_hz": 1.01e5}, ["max_signal_frequency_hz"]),
        ({"acquisition_duration_s": 10.0}, []),
        ({"acquisition_duration_s": 10.1}, ["acquisition_duration_s"]),
        ({"element_count": 1}, []),
        ({"element_count": 3}, ["element_count"]),
        ({"element_count": 4}, []),
        ({"element_count": 256}, []),
        ({"element_count": 257}, ["element_count"]),
    ],
)
def test_the_limits_of_a_range_belong_to_it(
    changes: dict[str, Any], named: list[str]
) -> None:
    """A value at a limit draws no finding, the next one beyond it does."""
    assert report_with(derived_channel(**changes)) == named


@pytest.mark.parametrize(
    ("frequency", "sampling", "named"),
    [
        (1.0e6, 2.0e8, []),
        (9.9e5, 2.0e8, ["max_signal_frequency_hz"]),
        (2.0e11, 8.0e11, ["sample_rate_hz"]),
        (2.1e11, 8.0e11, ["max_signal_frequency_hz", "sample_rate_hz"]),
    ],
)
def test_the_limits_of_the_drive_band_belong_to_it(
    frequency: float, sampling: float, named: list[str]
) -> None:
    """A sampling that resolves the upper limit is too fast for the facility clock."""
    channel = dataclasses.replace(
        channel_drive_reference(),
        max_signal_frequency_hz=frequency,
        sample_rate_hz=sampling,
    )
    assert report_with(channel) == named


@pytest.mark.parametrize(
    ("count", "named"), [(1, []), (2, ["element_count", "signals"])]
)
def test_only_an_array_needs_an_amplitude_signal(count: int, named: list[str]) -> None:
    """One element without an amplitude is no array, two are one."""
    signals = tuple(
        signal
        for signal in SIGNALS_CH_FLUTE_PROBE_ARRAY
        if signal.role is not SignalRole.AMPLITUDE
    )
    assert report_with(derived_channel(element_count=count, signals=signals)) == named


@pytest.mark.parametrize(
    ("sampling", "named"), [(1.0e6, []), (1.1e6, ["sample_rate_hz"])]
)
def test_a_clock_resolves_samples_down_to_its_own_resolution(
    sampling: float, named: list[str]
) -> None:
    """The shot clock has a resolution of one microsecond."""
    channel = dataclasses.replace(channel_diamagnetic(), sample_rate_hz=sampling)
    assert report_with(channel) == named
