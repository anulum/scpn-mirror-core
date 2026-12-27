# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — registry release tests

"""Tests that this repository accepts its own registry release and no other.

The project, its configurations and the two published releases stand here as
values of their own, so a changed constant of the validator fails these tests.
After every refusal the original files return and have to pass as before.
"""

from __future__ import annotations

import json
import shutil
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from preflight import run_command_gate
from validate_reactor_domain import main, release_configurations, validate_manifest

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "reactor-domain.json"
VALIDATOR = "tools/validate_reactor_domain.py"
RECORD = "tools/data/spo-registry-release.json"

PROJECT = "SCPN-MIRROR-CORE"
CONFIGURATIONS = ["gas_dynamic_mirror", "simple_magnetic_mirror", "tandem_mirror"]
RELEASE = ("1.0.0", "786d9542ce76c56dd7748fa948b17efed6c073525e527ce90e6d5e29a2d00090")
MAP_BLOCK = "source_registry"
OTHER = ("1.1.0", "6741f25892d81b24aa621ee4f56b5e785e8323eca6ccf9d9009ce2c8e53f4912")
OTHER_REASON = "only SCPN-LATTICE-FUSION-CORE and SCPN-MUON-FUSION-CORE use it"
#: The configurations with a namespace that the other release holds.
OTHER_EXTENSIONS = [
    {
        "confinement_family": "extension",
        "identifier": "scpn.reactor_systems:lattice_confinement_fusion",
        "topology": "deuterated metal lattice under external driver",
    },
    {
        "confinement_family": "extension",
        "identifier": "scpn.reactor_systems:muon_catalysed_fusion",
        "topology": "muon-catalysed hydrogen-isotope target",
    },
]
NEIGHBOUR = "SCPN-MAGNETIC-CUSP-CORE"
NEIGHBOUR_CONFIGURATION = "cusp"
EXTENSION_OWNERS = {
    "scpn.reactor_systems:lattice_confinement_fusion": "SCPN-LATTICE-FUSION-CORE",
    "scpn.reactor_systems:muon_catalysed_fusion": "SCPN-MUON-FUSION-CORE",
}

#: The own configurations and one that belongs to the neighbour.
ENLARGED = sorted([*CONFIGURATIONS, NEIGHBOUR_CONFIGURATION])

PASS = (0, ["reactor-domain: PASS"])
WRONG_PROJECT = f"project: must be {PROJECT!r}"
WRONG_CONFIGURATIONS = (
    f"configurations: must be exactly {CONFIGURATIONS!r}, "
    "the ones assigned to this project"
)
WRONG_RECEIVER = (
    f"spo_registry: wrong receiver: release {OTHER[0]} is not for {PROJECT}: "
    f"{OTHER_REASON}"
)
WRONG_PATH = (
    "spo_registry.source_path: must be "
    "src/scpn_phase_orchestrator/reactor_semantics/registry.py"
)
MAP_VERSION = f"map: registry version {RELEASE[0]!r} != map {OTHER[0]!r}"
MAP_DIGEST = "map: registry digest does not match the machine map"


def canonical(value: Any) -> bytes:
    """Encode a value the way the registry encodes the record it digests."""
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def other_record() -> bytes:
    """Return the complete record of the other release, proved by its digest."""
    record = json.loads((REPO / RECORD).read_bytes())
    configurations = [
        item for item in record["configurations"] if ":" not in item["identifier"]
    ]
    configurations += OTHER_EXTENSIONS
    record["configurations"] = sorted(configurations, key=lambda c: c["identifier"])
    record["version"] = OTHER[0]
    raw = canonical(record)
    assert sha256(raw).hexdigest() == OTHER[1]
    return raw


def manifest_with(**changes: Any) -> bytes:
    """Return this repository's manifest with some of its fields replaced."""
    manifest = json.loads(MANIFEST.read_bytes())
    manifest["spo_registry"].update(changes.pop("spo_registry", {}))
    return json.dumps({**manifest, **changes}).encode("utf-8")


def unrecognised(version: str, digest: str) -> str:
    """Return the finding for a pair that is no published release."""
    return (
        f"spo_registry: unrecognised pair: version {version!r} with digest "
        f"{digest} is no published release"
    )


def absent(identifier: str) -> str:
    """Return the finding for a name that the release does not contain."""
    return f"configurations: {[identifier]!r} not in registry release {RELEASE[0]}"


def changed(record: Path, content: bytes) -> str:
    """Return the finding for a record with other bytes."""
    return (
        f"registry record: {record}: digest {sha256(content).hexdigest()} is not the "
        f"one of the reviewed release {RELEASE[0]}"
    )


def pin(version: str, digest: str) -> dict[str, dict[str, str]]:
    """Return the change of a manifest that selects one pair."""
    return {"spo_registry": {"version": version, "digest_sha256": digest}}


def family_map() -> dict[str, Any]:
    """Return a family map that agrees with this repository."""
    blocks = {
        "source_registry": min(RELEASE, OTHER),
        "pending_registry_extension": max(RELEASE, OTHER),
    }
    owners = sorted(EXTENSION_OWNERS.values())
    machine_map: dict[str, Any] = {
        "schema_version": "1.1.0",
        "planned_repositories": sorted({PROJECT, NEIGHBOUR, *owners}),
        "existing_repositories": [],
        "shared_library_projects": {
            "SCPN-REACTOR-KERNELS": (
                "Shared physics, geometry, numerics, CAD, and meshing kernels; "
                "non-device library with zero SPO configuration assignments and "
                "no solver, control, safety, or machine-protection authority."
            )
        },
        "configuration_assignments": {
            NEIGHBOUR_CONFIGURATION: NEIGHBOUR,
            **EXTENSION_OWNERS,
            **dict.fromkeys(CONFIGURATIONS, PROJECT),
        },
    }
    for block, (version, digest) in blocks.items():
        machine_map[block] = {"version": version, "digest_sha256": digest}
    machine_map["pending_registry_extension"].update(
        consumers_pinning_this_release=owners,
        extension_identifiers=sorted(EXTENSION_OWNERS),
    )
    return machine_map


class Checkout:
    """A copy of the files that the command reads, and a family map beside it.

    Parameters
    ----------
    root
        Empty folder for the copy.
    """

    def __init__(self, root: Path) -> None:
        for name in (VALIDATOR, "tools/manifest_io.py", RECORD, "reactor-domain.json"):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / name, root / name)
        shutil.copy(REPO / "VALIDATION.md", root)
        self.root = root
        self.manifest = root / "reactor-domain.json"
        self.record = root / RECORD
        self.map = root / "family-map.json"
        self.map.write_text(json.dumps(family_map()), encoding="utf-8")

    def findings(self, machine_map: Path | None) -> list[str]:
        """Validate the copied manifest against the copied record."""
        return validate_manifest(self.manifest, machine_map, record=self.record)

    def content(self) -> dict[Path, bytes]:
        """Return the bytes of every file of the copy."""
        return {
            path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()
        }


@pytest.fixture
def checkout(tmp_path: Path) -> Checkout:
    """Return a fresh copy of the files that the command reads."""
    return Checkout(tmp_path)


def command(
    capsys: pytest.CaptureFixture[str], *arguments: str | Path
) -> tuple[int, list[str]]:
    """Run the command and return its exit status and the lines it printed."""
    status = main([str(argument) for argument in arguments])
    return status, capsys.readouterr().out.splitlines()


def refusal(findings: list[str]) -> tuple[int, list[str]]:
    """Return what the command gives for exactly these findings."""
    head = f"reactor-domain: FAIL findings={len(findings)}"
    return 1, [head, *(f"- {finding}" for finding in findings)]


def test_the_record_is_the_reviewed_release() -> None:
    """The record has the bytes of the release and holds the assigned members."""
    raw = (REPO / RECORD).read_bytes()
    record = json.loads(raw)
    assert sha256(raw).hexdigest() == RELEASE[1]
    assert raw == canonical(record)
    assert record["version"] == RELEASE[0]
    identifiers = [item["identifier"] for item in record["configurations"]]
    assert identifiers == sorted(set(identifiers))
    assert release_configurations(REPO / RECORD) == frozenset(identifiers)
    assert set(CONFIGURATIONS) <= set(identifiers)
    assert not set(record["aliases"]) & set(identifiers)


def test_the_command_needs_no_folder_map_or_installed_package(tmp_path: Path) -> None:
    """From another folder and without site-packages the manifest passes."""
    # -S leaves out every installed package, the registry's own included.
    bare = [sys.executable, "-S", str(REPO / VALIDATOR), str(MANIFEST)]
    elsewhere = run_command_gate("reactor-domain", bare, tmp_path)
    assert elsewhere == run_command_gate("reactor-domain", bare, REPO)
    assert (elsewhere.passed, elsewhere.detail) == (True, "")


CANDIDATES = [
    pytest.param(pin(*OTHER), [WRONG_RECEIVER], id="other-release"),
    *(
        pytest.param(pin(version, digest), [unrecognised(version, digest)], id=label)
        for label, version, digest in (
            ("own-version-other-digest", RELEASE[0], OTHER[1]),
            ("other-version-own-digest", OTHER[0], RELEASE[1]),
            ("unknown-version", "2.0.0", RELEASE[1]),
            ("unknown-digest", RELEASE[0], sha256(b"another record").hexdigest()),
            ("zero-digest", RELEASE[0], "0" * 64),
        )
    ),
    pytest.param(
        {"configurations": ENLARGED}, [WRONG_CONFIGURATIONS], id="member-of-a-neighbour"
    ),
    pytest.param(
        {"configurations": CONFIGURATIONS[1:]},
        [WRONG_CONFIGURATIONS],
        id="missing-member",
    ),
    pytest.param(
        {"configurations": CONFIGURATIONS[::-1]},
        ["configurations: identifiers must be sorted", WRONG_CONFIGURATIONS],
        id="other-order",
    ),
    pytest.param(
        {"configurations": [CONFIGURATIONS[0], *CONFIGURATIONS]},
        ["configurations: identifiers must be unique", WRONG_CONFIGURATIONS],
        id="duplicate-member",
    ),
    pytest.param(
        {"configurations": ["frc"]},
        [WRONG_CONFIGURATIONS, absent("frc")],
        id="alias",
    ),
    pytest.param(
        {"configurations": ["lattice_confinement_fusion"]},
        [WRONG_CONFIGURATIONS, absent("lattice_confinement_fusion")],
        id="extension-without-its-namespace",
    ),
    pytest.param({"project": NEIGHBOUR}, [WRONG_PROJECT], id="other-project"),
    pytest.param(
        {"project": NEIGHBOUR, "configurations": [NEIGHBOUR_CONFIGURATION]},
        [WRONG_PROJECT, WRONG_CONFIGURATIONS],
        id="selection-of-a-neighbour",
    ),
    pytest.param(
        {"spo_registry": {"source_path": "registry.py"}}, [WRONG_PATH], id="other-path"
    ),
]


@pytest.mark.parametrize(("changes", "findings"), CANDIDATES)
def test_another_selection_is_refused_with_and_without_the_map(
    checkout: Checkout,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, Any],
    findings: list[str],
) -> None:
    """Each wrong selection gives its own findings, the same in both modes."""
    original = checkout.manifest.read_bytes()
    alone = (checkout.manifest,)
    mapped = (checkout.manifest, "--map", checkout.map)
    assert command(capsys, *alone) == command(capsys, *mapped) == PASS
    checkout.manifest.write_bytes(manifest_with(**changes))
    assert command(capsys, *alone) == refusal(findings)
    assert command(capsys, *mapped) == refusal(findings)
    checkout.manifest.write_bytes(original)
    assert command(capsys, *alone) == command(capsys, *mapped) == PASS


def changed_records() -> dict[str, bytes]:
    """Return files that look like the record and are not the reviewed bytes."""
    raw = (REPO / RECORD).read_bytes()
    record = json.loads(raw)
    aliases = {**record["aliases"], "frc": "beam_target"}
    version = canonical({"version": RELEASE[0]})[1:-1]
    return {
        "other-release": other_record(),
        "changed-alias": canonical({**record, "aliases": aliases}),
        "other-order": canonical(
            {**record, "configurations": record["configurations"][::-1]}
        ),
        "final-newline": raw + b"\n",
        "byte-order-mark": b"\xef\xbb\xbf" + raw,
        "repeated-key": raw[:-1] + b"," + version + b"}",
        "wrong-shape": canonical([record]),
        "wrapped-record": canonical({"release": record}),
        "not-json": b"registry 1.0.0",
        "empty": b"",
    }


@pytest.mark.parametrize("label", changed_records())
def test_a_changed_record_is_refused_with_and_without_the_map(
    checkout: Checkout, label: str
) -> None:
    """A record with other bytes is refused, also when its own digest is right."""
    original = checkout.record.read_bytes()
    other = changed_records()[label]
    for machine_map in (None, checkout.map):
        assert checkout.findings(machine_map) == []
        checkout.record.write_bytes(other)
        assert checkout.findings(machine_map) == [changed(checkout.record, other)]
        checkout.record.write_bytes(original)
        assert checkout.findings(machine_map) == []


def test_an_absent_record_is_refused(checkout: Checkout) -> None:
    """Without the record nothing passes, whatever the map says."""
    original = checkout.record.read_bytes()
    for machine_map in (None, checkout.map):
        checkout.record.unlink()
        (finding,) = checkout.findings(machine_map)
        assert finding.startswith("registry record: [Errno 2] No such file")
        checkout.record.write_bytes(original)
        assert checkout.findings(machine_map) == []


def test_the_command_reads_the_record_beside_itself(
    checkout: Checkout, capsys: pytest.CaptureFixture[str]
) -> None:
    """A changed record stops the tool beside it, and only that one."""
    arguments = [str(checkout.manifest), "--map", str(checkout.map)]
    tool = [sys.executable, "-B", str(checkout.root / VALIDATOR), *arguments]
    first = run_command_gate("reactor-domain", tool, REPO)
    assert (first.passed, first.detail) == (True, "")
    original = checkout.record.read_bytes()
    other = other_record()
    checkout.record.write_bytes(other)
    before = checkout.content()
    refused = run_command_gate("reactor-domain", tool, REPO)
    status, lines = refusal([changed(checkout.record, other)])
    assert (refused.passed, refused.detail) == (status == 0, "\n".join(lines))
    assert command(capsys, checkout.manifest) == PASS
    assert checkout.content() == before
    checkout.record.write_bytes(original)
    assert run_command_gate("reactor-domain", tool, REPO) == first


OWNERS = sorted(EXTENSION_OWNERS.values())
CONSUMERS = (
    "map: consumers_pinning_this_release must name each owner of an extension once: "
    f"{OWNERS!r}"
)
MOVED = (
    f"map: the release of {PROJECT} must come from source_registry, "
    "not from pending_registry_extension"
)
MAPS = [
    pytest.param(
        {MAP_BLOCK: {"version": OTHER[0], "digest_sha256": OTHER[1]}},
        [MAP_VERSION, MAP_DIGEST],
        id="other-release",
    ),
    pytest.param(
        {MAP_BLOCK: {"version": RELEASE[0], "digest_sha256": OTHER[1]}},
        [MAP_DIGEST],
        id="mixed-pair",
    ),
    pytest.param(
        {MAP_BLOCK: None}, [f"map: {MAP_BLOCK} must be an object"], id="no-release"
    ),
    pytest.param(
        {"configuration_assignments": {CONFIGURATIONS[0]: NEIGHBOUR}},
        [f"map: configurations {CONFIGURATIONS!r} != assigned {CONFIGURATIONS[1:]!r}"],
        id="member-given-to-a-neighbour",
    ),
    pytest.param(
        {"configuration_assignments": {"forbidden": "SCPN-REACTOR-KERNELS"}},
        ["map: shared libraries cannot own configurations ['forbidden']"],
        id="configuration-given-to-the-shared-library",
    ),
    pytest.param(
        {"planned_repositories": [NEIGHBOUR]},
        [f"map: project {PROJECT!r} is not a mapped repository"],
        id="project-not-mapped",
    ),
    pytest.param(
        {"pending_registry_extension": []},
        ["map: pending_registry_extension must be an object"],
        id="extension-is-no-object",
    ),
    pytest.param(
        {
            "pending_registry_extension": {
                "consumers_pinning_this_release": [*OWNERS, OWNERS[0]]
            }
        },
        [CONSUMERS],
        id="extension-names-an-owner-twice",
    ),
    pytest.param(
        {"pending_registry_extension": {"consumers_pinning_this_release": "all"}},
        [CONSUMERS],
        id="extension-names-no-owners",
    ),
    pytest.param(
        {"pending_registry_extension": {"extension_identifiers": ["cusp"]}},
        [f"map: extension_identifiers must be {sorted(EXTENSION_OWNERS)!r}"],
        id="extension-names-other-configurations",
    ),
    pytest.param(
        {
            "pending_registry_extension": {
                "consumers_pinning_this_release": sorted([*OWNERS, PROJECT])
            }
        },
        [CONSUMERS, MOVED, MAP_VERSION, MAP_DIGEST],
        id="project-moved-to-the-extension",
    ),
]


def map_with(changes: dict[str, Any]) -> bytes:
    """Return the agreeing map with some of its fields replaced."""
    machine_map = family_map()
    for name, value in changes.items():
        old = machine_map[name]
        machine_map[name] = {**old, **value} if isinstance(value, dict) else value
    return json.dumps(machine_map).encode("utf-8")


@pytest.mark.parametrize(("changes", "findings"), MAPS)
def test_a_map_that_disagrees_is_refused(
    checkout: Checkout,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, Any],
    findings: list[str],
) -> None:
    """The map has to give this project its own release and configurations."""
    original = checkout.map.read_bytes()
    mapped = (checkout.manifest, "--map", checkout.map)
    assert command(capsys, *mapped) == PASS
    checkout.map.write_bytes(map_with(changes))
    assert command(capsys, *mapped) == refusal(findings)
    assert command(capsys, checkout.manifest) == PASS
    checkout.map.write_bytes(original)
    assert command(capsys, *mapped) == PASS


@pytest.mark.parametrize(
    ("changes", "map_changes", "findings", "map_findings"),
    [
        pytest.param(
            pin(*OTHER),
            {MAP_BLOCK: {"version": OTHER[0], "digest_sha256": OTHER[1]}},
            [WRONG_RECEIVER],
            [MAP_VERSION, MAP_DIGEST],
            id="release",
        ),
        pytest.param(
            {"configurations": ENLARGED},
            {"configuration_assignments": {NEIGHBOUR_CONFIGURATION: PROJECT}},
            [WRONG_CONFIGURATIONS],
            [f"map: configurations {CONFIGURATIONS!r} != assigned {ENLARGED!r}"],
            id="configurations",
        ),
    ],
)
def test_a_map_changed_together_with_the_manifest_grants_nothing(
    checkout: Checkout,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, Any],
    map_changes: dict[str, Any],
    findings: list[str],
    map_findings: list[str],
) -> None:
    """A map and a manifest that agree with each other are both refused."""
    originals = {path: path.read_bytes() for path in (checkout.manifest, checkout.map)}
    mapped = (checkout.manifest, "--map", checkout.map)
    checkout.manifest.write_bytes(manifest_with(**changes))
    checkout.map.write_bytes(map_with(map_changes))
    assert command(capsys, checkout.manifest) == refusal(findings)
    assert command(capsys, *mapped) == refusal([*findings, *map_findings])
    for path, content in originals.items():
        path.write_bytes(content)
    assert command(capsys, *mapped) == PASS
