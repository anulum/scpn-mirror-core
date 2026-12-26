<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN Mirror Core — change fragment
-->

The development tools are declared as dependency groups in `pyproject.toml`; the
`requirements-*.in` files for the tools are gone. The package names its licence files in its
metadata, and `pylock.toml` and `pylock.cad.toml` lock the runtime dependencies without
and with the CAD extra.
