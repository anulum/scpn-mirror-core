<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN Mirror Core — change fragment
-->

The native crate forbids unsafe code. Its dependencies, its feature sets on the
oldest supported Rust and its public interface are checked; its tests cover every line and
also run on that Rust, in Miri, with the address sanitizer and with cargo-careful; Kani proves two
properties. The parity tests also run on CPython 3.14 without the interpreter lock.
