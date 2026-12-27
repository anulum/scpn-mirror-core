<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN Mirror Core — change fragment
-->

- A configuration refuses an unknown member inside its nested objects, and a
  diagnostic plan refuses one inside its binding. These objects were not
  checked, so a misspelt or added member passed in silence.
- The declared objects refuse a truth value where a number belongs, and a
  number with a fraction where a count belongs. They accepted such values and
  wrote a document that their own parser refuses.
