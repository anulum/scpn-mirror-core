<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN Mirror Core — pull request template
-->

## What and why

<!-- One paragraph: what changes and the reason. -->

## Boundary check

- [ ] The change stays inside the magnetic-mirror device boundary (no solver
      mathematics, no control admission, no actuation, no presentation-layer
      work).
- [ ] Evidence maturity stays truthful: no capability or claim is added
      without the evidence its target state requires.

## Gates

- [ ] `make lint` passes
- [ ] `make typecheck` passes
- [ ] `make test` passes (100 % statement and branch coverage on `src/` and `tools/`)
- [ ] `make validate` passes (manifest, descriptor, inventory, workflows, public API)
- [ ] `reuse lint` and `actionlint` pass
- [ ] `make links` and `make changelog` pass
- [ ] Documentation and a change fragment updated where behaviour changed

## Notes for the reviewer

<!-- Anything non-obvious: decisions, alternatives rejected, follow-ups. -->
