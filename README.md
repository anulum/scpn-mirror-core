<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN Mirror Core — README
-->

<div align="center">
  <img src="docs/assets/repo_header.png"
       alt="An open magnetic flux tube narrows at two mirror regions.">
</div>

# SCPN Mirror Core

[![CI](https://github.com/anulum/scpn-mirror-core/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/scpn-mirror-core/actions/workflows/ci.yml)
[![CodeQL](https://github.com/anulum/scpn-mirror-core/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/anulum/scpn-mirror-core/actions/workflows/codeql.yml)
[![Pre-commit](https://github.com/anulum/scpn-mirror-core/actions/workflows/pre-commit.yml/badge.svg?branch=main)](https://github.com/anulum/scpn-mirror-core/actions/workflows/pre-commit.yml)
[![Security audit](https://github.com/anulum/scpn-mirror-core/actions/workflows/security-audit.yml/badge.svg?branch=main)](https://github.com/anulum/scpn-mirror-core/actions/workflows/security-audit.yml)
[![Docs](https://github.com/anulum/scpn-mirror-core/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/anulum/scpn-mirror-core/actions/workflows/docs.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/anulum/scpn-mirror-core/badge)](https://scorecard.dev/viewer/?uri=github.com/anulum/scpn-mirror-core)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24960674.svg)](https://doi.org/10.5281/zenodo.24960674)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Commercial license available](https://img.shields.io/badge/Commercial_license-available-success.svg)](mailto:protoscience@anulum.li?subject=SCPN%20Mirror%20Core%20Commercial%20License)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/anulum)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-anulum-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/anulum)

Governed device-family repository for magnetic-mirror fusion systems within
the SCPN Reactor Systems Research Group. This repository is the designated
owner of device-level truth for the three mirror configurations of the SCPN
Phase Orchestrator reactor registry: `simple_magnetic_mirror` (linear
magnetic mirror), `tandem_mirror` (multi-cell linear mirror), and
`gas_dynamic_mirror` (collisional linear mirror).

**Evidence maturity: `computational_prototype`** (per-capability; ADR 0002).
Five capabilities are implemented: the device configuration model —
validated parameter objects with documented consistency estimates,
canonical serialisation, and a data-only SPO registry pin
(evidence: `VALIDATION.md#device-configuration-model`); the
diagnostic and clock semantics model — synthetic channel and clock
declarations aligned fail-closed with the pinned SPO observability
catalogue (ADR 0003, evidence:
`VALIDATION.md#diagnostic-and-clock-semantics`); and the level-0 device
physics — published mirror scalings and closed forms (diamagnetic mirror
ratio and loss boundary, collisional time scales, classical and
gas-dynamic confinement scalings, FLR criterion, fast-ion adiabaticity,
and the tandem Pastukhov chain) evaluated on the validated configuration
through the pinned shared numerics kernels of `scpn-reactor-kernels`,
with optional native kernels proven bit-exact against the Python floor
(ADR 0005 and ADR 0006, evidence: `VALIDATION.md#level-0-device-physics`);
the device 3D model — ten analytic bodies of a validated mechanical
envelope, whose plasma body is a **flux tube** built from a declared axial
field profile under flux conservation, refused unless it passes the
mirror-coil bore it has to clear (ADR 0007, evidence:
`VALIDATION.md#device-3d-model`); and the device CAD model — the same ten
bodies as exact B-rep solids with a deterministic STEP export, on an
optional CAD extra and checked fail-closed against the analytic closed
forms (ADR 0008, evidence: `VALIDATION.md#device-cad-model`).
No parameter set, channel or dimension describes any real machine or
diagnostic; the claim inventory is empty and verified by the domain
validator.

## Scope

This repository owns, for the magnetic-mirror device family:

- the device geometry and its 3D and CAD models: the mechanical envelope
  of the assembly and the ten bodies derived from it at both tiers, on the
  shared geometry and CAD kernels (no equation is solved and no
  engineering property is carried);
- the analytic device physics models: closed-form and 0-D models from the
  mirror literature evaluated on the validated configuration (no solver
  code, no FUSION seam); the transcendental kernels they use are the
  shared kernel library's, pinned here, not owned here;
- the device boundary: plant and experiment truth, lifecycle, and
  configuration policy for open-field-line linear devices confined axially
  by magnetic mirror forces — the single-cell mirror (loss-cone-governed
  kinetic confinement), the tandem mirror (end-cell electrostatic plugging
  of a central cell), and the gas-dynamic mirror (high-collisionality
  regime with mirror ratio-governed outflow);
- axial-confinement semantics: loss-cone population declarations,
  end-plug and thermal-barrier potential declarations, and expander/end-tank
  boundary conditions;
- diagnostic semantics, reference frames, and clock identity declarations;
- actuator-response model boundaries and the declared safety envelope;
- the device-owned CONTROL adapter specification;
- the binding to the SCPN Phase Orchestrator reactor registry
  (version `1.0.0`, digest
  `786d9542ce76c56dd7748fa948b17efed6c073525e527ce90e6d5e29a2d00090`);
- the machine-readable domain manifest `reactor-domain.json` and the derived
  Studio portfolio descriptor (integration state `not_federated`).

## Explicit exclusions

- **Magnetic cusp confinement**: `SCPN-MAGNETIC-CUSP-CORE`.
- **Electrostatic confinement** (gridded IEC and Polywell-style devices):
  `SCPN-IEC-CORE`.
- **Levitated dipole**: `SCPN-LEVITATED-DIPOLE-CORE`.
- **Toroidal systems**: `SCPN-TOKAMAK-CORE` and the other closed-field
  device cores.
- **Solver mathematics and validation evidence**: `SCPN-FUSION-CORE` until
  an exact surface passes the reactor family migration gate; no solver code
  exists in, or was copied into, this repository.
- **Typed signal semantics and comparability**: `SCPN-PHASE-ORCHESTRATOR`
  (review-only output; never actuation).
- **Control admission and action formation**: `SCPN-CONTROL` is the sole
  software authority that forms an admitted `ControlAction`.
- **Machine protection**: independent systems retain the final veto.
- **Portfolio presentation, identity, entitlement, and execution gating**:
  `SCPN-STUDIO`.

## Non-claims

This repository is not machine-ready, not safety-certified, and not
reactor-ready. It contains no implemented solver, no controller, no
experimental correlation, no dataset, and no published
artefact, and no parameter set describes or validates any real machine. Cell-count, plugging-scheme, and fuel-cycle choices
are configuration facets, not separate claims. No capability has reached any
evidence-maturity state beyond `computational_prototype`.

Local Python/native and CAD timings are recorded in
[`docs/benchmarks.md`](docs/benchmarks.md). They measure synthetic operations
on a shared workstation. The current dependency and export limitations are
recorded in [`VALIDATION.md`](VALIDATION.md#shared-kernel-dependency).

## Installation

The package needs Python 3.13 or later. It is installed from this
repository; it is not on PyPI yet.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install "scpn-mirror-core @ git+https://github.com/anulum/scpn-mirror-core.git@v0.1.0"
```

The optional CAD back-end (B-rep geometry and STEP export) is the `cad`
extra; it also needs the host's OpenGL utility library (`libglu1-mesa` on
Debian and Ubuntu):

```bash
python -m pip install "scpn-mirror-core[cad] @ git+https://github.com/anulum/scpn-mirror-core.git@v0.1.0"
```

For an environment whose every download is checked against a hash, install
from a checkout of the release tag. The build back-end comes from its own
hash-locked set first, and both packages are then built without build
isolation, so pip fetches nothing unhashed:

```bash
git clone --branch v0.1.0 https://github.com/anulum/scpn-mirror-core.git
cd scpn-mirror-core
python -m pip install --require-hashes -r requirements-build.txt
python -m pip install --no-build-isolation --require-hashes -r requirements-kernels.txt
python -m pip install --no-build-isolation --no-deps .
```

## Quick start

Validate a synthetic simple-mirror configuration and evaluate its level-0
vacuum and diamagnetic mirror ratios at a midplane beta of 0.36. The
parameter set describes no real machine; the registry pin is the one this
repository binds to.

```python
from scpn_mirror_core import configuration_from_record
from scpn_mirror_core.physics import mirror_ratio

record = {
    "identifier": "simple_magnetic_mirror",
    "field": {"b_max_t": 10.0, "b_min_t": 1.0},
    "layout": {"central_cell_length_m": 5.0, "end_plug_cell_count": 0},
    "collisional_regime": False,
    "registry": {
        "version": "1.0.0",
        "digest_sha256": "786d9542ce76c56dd7748fa948b17efed6c073525e527ce90e6d5e29a2d00090",
    },
}
configuration = configuration_from_record(record)
print(configuration.digest_sha256())
ratio = mirror_ratio(configuration, midplane_beta=0.36)
print(f"vacuum ratio {ratio.vacuum_ratio:.1f}")
print(f"diamagnetic ratio {ratio.effective_ratio:.2f} at beta 0.36")
```

It prints the configuration digest and both mirror ratios:

```text
c52125aad8a20a5012a3a183698e743d4d31f274775d2f4d6a0b1c438c77caab
vacuum ratio 10.0
diamagnetic ratio 12.50 at beta 0.36
```

`tests/test_readme_quick_start.py` runs this example and compares its output
with the text above. The tutorial
[`docs/tutorials/simple-mirror.md`](docs/tutorials/simple-mirror.md) continues
from here to the complete level-0 record.

## Architecture

The five-surface boundary and the position of this repository in the SCPN
ecosystem are defined in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
fixed by
[`docs/adr/0001-repository-boundary.md`](docs/adr/0001-repository-boundary.md).
The threat model is in [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md); the
CONTROL adapter contract is in
[`docs/CONTROL_ADAPTER_SPECIFICATION.md`](docs/CONTROL_ADAPTER_SPECIFICATION.md).

## Validation

Every gate currently active in this repository is listed in
[`VALIDATION.md`](VALIDATION.md). The local sequence is:

```bash
make lint        # ruff, pydoclint, bandit, import contracts, declared dependencies
make typecheck   # mypy --strict and basedpyright
make test        # pytest with 100 % statement and branch coverage, then with runtime type checks
make validate    # domain manifest, descriptor, inventory, workflow and public API checks
make links       # strict documentation site and its internal links
make changelog   # change fragments render
make preflight   # the full fail-closed gate sequence
```

## Security

See [`SECURITY.md`](SECURITY.md) for the supported states and the private
reporting route (<protoscience@anulum.li>).

## Licensing

AGPL-3.0-or-later for the public repository, with a commercial licence
available (see [`NOTICE.md`](NOTICE.md)). Licence texts are under
[`LICENSES/`](LICENSES/); machine-readable licensing metadata follows
REUSE 3.x (`REUSE.toml`).

## Citation

Citation metadata is provided in [`CITATION.cff`](CITATION.cff). Every release
is archived on Zenodo under the concept DOI
[10.5281/zenodo.24960674](https://doi.org/10.5281/zenodo.24960674), which always
resolves to the latest version. The source archive of version 0.1.0 has the
version DOI [10.5281/zenodo.24960675](https://doi.org/10.5281/zenodo.24960675).

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/anulum_logo.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>

## Text and data mining reservation

The rightsholder, Miroslav Šotek (ANULUM), expressly reserves the use of the
works in this repository for text and data mining, including the collection of
this content for, and its use in, training, fine-tuning or evaluating machine
learning and artificial intelligence models, in accordance with Article 4(3) of
Directive (EU) 2019/790 and the national provisions transposing it.

No permission for such use has been granted beyond what the licence in
`LICENSE` grants. This reservation does not change that licence: uses the
licence permits remain permitted on its terms, including its attribution and
share-alike conditions.

Reservation made on 2026-12-08. Requests for permission: contact the
rightsholder through the contact listed in this repository.
