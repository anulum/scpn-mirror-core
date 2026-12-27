// SPDX-License-Identifier: AGPL-3.0-or-later
// Commercial license available
// © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
// © Code 2020–2026 Miroslav Šotek. All rights reserved.
// ORCID: 0009-0009-3560-0851
// Contact: www.anulum.li | protoscience@anulum.li
// SCPN Mirror Core — native kernels against the reference values

//! Every kernel meets the values that the published equations give with
//! sixty decimal digits, and every threshold decides as it is documented.

use scpn_mirror_native::adiabaticity::{adiabaticity, ADIABATICITY_THRESHOLD};
use scpn_mirror_native::collisions::collision_times;
use scpn_mirror_native::confinement::confinement_scalings;
use scpn_mirror_native::mirror::{effective_ratio, loss_boundary};
use scpn_mirror_native::stability::{flr_criterion, ion_gyromotion, FLR_MODE_THRESHOLD};
use scpn_mirror_native::tandem::tandem_confinement;

/// Written by `tools/make_physics_reference.py`.
const TABLE: &str = include_str!("physics_reference.txt");

/// Largest distance in steps of binary64: the rounding of the longest formula
/// with room to spare.
const LARGEST_DISTANCE: u64 = 16;

/// Count the binary64 values from one number to the other; both zeros are one.
fn steps_between(one: f64, other: f64) -> u64 {
    let place = |value: f64| {
        let bits = i64::from_ne_bytes(value.to_ne_bytes());
        if bits >= 0 {
            bits
        } else {
            i64::MIN - bits
        }
    };
    place(one).abs_diff(place(other))
}

/// One output of a kernel in the words of the table.
#[derive(Debug, Clone, Copy)]
enum Output {
    Number(f64),
    Optional(Option<f64>),
    Flag(bool),
    OptionalFlag(Option<bool>),
    Count(u64),
}

impl Output {
    /// Compare with one word of the table.
    fn meets(self, expected: &str) -> bool {
        match self {
            Self::Number(value) | Self::Optional(Some(value)) => {
                let reference: f64 = expected.parse().expect("a number of the table");
                steps_between(value, reference) <= LARGEST_DISTANCE
            }
            Self::Flag(value) | Self::OptionalFlag(Some(value)) => expected == value.to_string(),
            Self::Optional(None) | Self::OptionalFlag(None) => expected == "none",
            Self::Count(value) => expected == value.to_string(),
        }
    }
}

/// Evaluate the kernel that a line of the table names.
fn evaluate(function: &str, x: &[f64]) -> Vec<Output> {
    use Output::{Count, Flag, Number, Optional, OptionalFlag};
    match function {
        "steps_between" => vec![Count(steps_between(x[0], x[1]))],
        "effective_ratio" => vec![Number(effective_ratio(x[0], x[1]))],
        "loss_boundary" => {
            let b = loss_boundary(x[0], x[1], x[2], x[3]);
            vec![
                Number(b.potential_factor),
                Number(b.sine_squared),
                Number(b.isotropic_fraction),
                Flag(b.fully_confined),
                Flag(b.no_trapped_region),
            ]
        }
        "collision_times" => {
            let c = collision_times(x[0], x[1], x[2], x[3], x[4]).expect("times");
            vec![
                Number(c.density_unit),
                Number(c.slowing_time_s),
                Number(c.ion_scattering_time_s),
                Number(c.electron_scattering_time_s),
                Number(c.equal_time_electron_temperature_kev),
            ]
        }
        "confinement_scalings" => {
            let s = confinement_scalings(x[0], x[1], x[2], x[3], x[4], x[5]).expect("scalings");
            vec![
                Number(s.log10_mirror_ratio),
                Number(s.classical_time_s),
                Number(s.sound_speed_m_s),
                Number(s.gas_dynamic_time_s),
                Number(s.gas_dynamic_printed_time_s),
            ]
        }
        "flr_criterion" => {
            let f = flr_criterion(x[0], x[1], x[2], x[3], x[4], x[5]);
            vec![
                Number(f.ion_speed_m_s),
                Number(f.cyclotron_frequency_rad_s),
                Number(f.ion_gyroradius_m),
                Number(f.critical_mode_number),
                Flag(f.m2_stabilised),
            ]
        }
        "adiabaticity" => {
            let a = adiabaticity(x[0], x[1], x[2], x[3], x[4], x[5]);
            vec![
                Number(a.parallel_speed_m_s),
                Optional(a.parallel_gyroradius_m),
                Optional(a.alpha),
                OptionalFlag(a.adiabatic),
            ]
        }
        "tandem_confinement" => {
            let t = tandem_confinement(
                x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], x[8], x[9], x[10], x[11],
            )
            .expect("tandem");
            vec![
                Number(t.ion_confining_potential_kev),
                Number(t.potential_ratio),
                Number(t.pastukhov_function),
                Number(t.ion_scattering_time_s),
                Number(t.pastukhov_time_s),
                Number(t.ion_thermal_speed_m_s),
                Number(t.trapping_time_s),
                Number(t.ion_gyroradius_m),
                Number(t.radial_time_s),
                Number(t.combined_time_s),
                Number(t.hole_denominator),
                Optional(t.ambipolar_hole_energy_kev),
            ]
        }
        other => panic!("the table names an unknown kernel: {other}"),
    }
}

#[test]
fn every_kernel_meets_the_published_equations() {
    let mut lines = 0;
    for line in TABLE.lines().filter(|line| !line.starts_with('#')) {
        let (left, right) = line.split_once(" = ").expect("a line of the table");
        let mut words = left.split(' ');
        let function = words.next().expect("a function");
        let inputs: Vec<f64> = words.map(|word| word.parse().expect("an input")).collect();
        let outputs = evaluate(function, &inputs);
        let expected: Vec<&str> = right.split(' ').collect();
        assert_eq!(outputs.len(), expected.len(), "{line}");
        for (place, (output, word)) in outputs.iter().zip(&expected).enumerate() {
            assert!(output.meets(word), "{line}: output {place} is {output:?}");
        }
        lines += 1;
    }
    assert_eq!(lines, 28);
}

#[test]
fn a_critical_mode_number_of_exactly_two_is_not_stabilised() {
    let (_, _, gyroradius) = ion_gyromotion(25.0, 2.0, 1.0, 0.86);
    let f = flr_criterion(1.0, 1.0 / gyroradius, 25.0, 2.0, 1.0, 0.86);
    assert_eq!(f.critical_mode_number, FLR_MODE_THRESHOLD);
    assert!(!f.m2_stabilised);
}

#[test]
fn an_adiabaticity_of_exactly_ten_is_not_adiabatic() {
    let (_, _, gyroradius) = ion_gyromotion(25.0, 2.0, 1.0, 0.86);
    let a = adiabaticity(10.0 * gyroradius, 1.0, 25.0, 2.0, 1.0, 0.86);
    assert_eq!(a.alpha, Some(ADIABATICITY_THRESHOLD));
    assert_eq!(a.adiabatic, Some(false));
}

#[test]
fn a_hole_denominator_of_exactly_zero_has_no_energy() {
    let t = tandem_confinement(
        1.0, 5.0e20, 1.0e20, 5.0, 10.0, 2.5, 1.0, 0.86, 10.0, 0.2, 30.0, 0.0,
    )
    .expect("tandem");
    assert_eq!(t.hole_denominator, 0.0);
    assert!(t.ambipolar_hole_energy_kev.is_none());
}

#[test]
fn the_edges_of_the_loss_boundary_belong_to_the_extremes() {
    let confined = loss_boundary(10.0, -1.0, 5.0, 5.0);
    assert_eq!(confined.potential_factor, 0.0);
    assert!(confined.fully_confined && !confined.no_trapped_region);
    let lost = loss_boundary(2.0, 1.0, 5.0, 5.0);
    assert_eq!(lost.sine_squared, 1.0);
    assert!(lost.no_trapped_region && !lost.fully_confined);
}
