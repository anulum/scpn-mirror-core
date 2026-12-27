# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN Mirror Core — reactor-domain manifest validator

"""Fail closed when the reactor-domain manifest violates its contract.

The validator enforces the ``scpn.reactor-domain.v1`` schema, the
maturity-independent boundary invariants of the SCPN reactor family
repository standard (empty claims inventory, ``not_federated`` Studio
state, no adapter implementation, empty solver seams), the per-state
capability rules (empty at ``architecture_only``; the ratified item shape
with resolvable evidence pointers and the ADR 0002 ceiling rule at every
implemented state), the review-only SPO profile, the no-direct-actuation
adapter boundary, and the machine-protection final-veto declaration.

The project, its configurations and the one registry release it uses are
constants of this module, set by review. The manifest has to agree with them,
and so has the release record in ``tools/data``, which is found beside this
file and not beside the manifest. With ``--map`` the portfolio machine map has
to agree with them too: project membership, the assigned configuration set,
and the block and the pair of version and digest that the release comes from.
Neither the manifest nor the map can select another release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

from manifest_io import load_json_object

SCHEMA: Final = "scpn.reactor-domain.v1"
SCHEMA_VERSION: Final = "1.0.0"
GROUP_IDENTITY: Final = "SCPN-REACTOR-SYSTEMS"
LICENSE_IDENTIFIER: Final = "AGPL-3.0-or-later"
EVIDENCE_STATES: Final = (
    "architecture_only",
    "computational_prototype",
    "benchmark_validated",
    "external_code_parity",
    "experiment_correlated",
    "control_research_ready",
)
#: The registry in https://github.com/anulum/scpn-phase-orchestrator, from the
#: root of that repository.
SPO_REGISTRY_SOURCE: Final = "src/scpn_phase_orchestrator/reactor_semantics/registry.py"
#: The receiver of the registry release: this project and the configurations
#: that are assigned to it, in order.
RECEIVER_PROJECT: Final = "SCPN-MIRROR-CORE"
RECEIVER_CONFIGURATIONS: Final = (
    "gas_dynamic_mirror",
    "simple_magnetic_mirror",
    "tandem_mirror",
)
#: Version and digest of the one release that this project uses, and the block
#: of the family map that carries it.
RECEIVER_RELEASE: Final = (
    "1.0.0",
    "786d9542ce76c56dd7748fa948b17efed6c073525e527ce90e6d5e29a2d00090",
)
RECEIVER_MAP_BLOCK: Final = "source_registry"
#: The other published releases, each with the reason why it is wrong here.
#: They are refused like every other pair; a mix-up gets its own finding.
OTHER_RELEASES: Final = {
    (
        "1.1.0",
        "6741f25892d81b24aa621ee4f56b5e785e8323eca6ccf9d9009ce2c8e53f4912",
    ): "only SCPN-LATTICE-FUSION-CORE and SCPN-MUON-FUSION-CORE use it",
}
#: The canonical record of the release, one line of JSON without a final
#: newline. Its SHA-256 is the digest above.
RELEASE_RECORD: Final = (
    Path(__file__).resolve().parent / "data" / "spo-registry-release.json"
)
HEX_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
IDENTIFIER: Final = re.compile(r"^[a-z][a-z0-9_]*$")
#: Namespaced registry extension identifier (``namespace.part:name``), the
#: form the SPO registry admits for extensions beyond its built-ins.
NAMESPACED_IDENTIFIER: Final = re.compile(
    r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*:[a-z][a-z0-9_]*$"
)
COMMIT_OBJECT: Final = re.compile(r"^[0-9a-f]{40}$")
PEP440_VERSION: Final = re.compile(
    r"^(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}"
    r"(?:(?:a|b|rc)(?:0|[1-9]\d*))?"
    r"(?:\.post(?:0|[1-9]\d*))?"
    r"(?:\.dev(?:0|[1-9]\d*))?"
    r"(?:\+[a-z0-9]+(?:[._-][a-z0-9]+)*)?$"
)
FAMILY_MAP_SCHEMA_VERSION: Final = "1.1.0"
KERNEL_LIBRARY_DISTRIBUTION: Final = "scpn-reactor-kernels"
KERNEL_LIBRARY_FIELDS: Final = frozenset(
    {"distribution", "version", "source_commit", "inventory_sha256", "kernels"}
)
KERNEL_OWNER: Final = "SCPN-REACTOR-KERNELS"
KERNEL_UMBRELLA_DOMAIN: Final = "shared_physics_geometry_and_numerics_kernels"
KERNEL_LIBRARY_BOUNDARY: Final = (
    "Shared physics, geometry, numerics, CAD, and meshing kernels; non-device "
    "library with zero SPO configuration assignments and no solver, control, "
    "safety, or machine-protection authority."
)


def _require_string(
    manifest: dict[str, Any], field: str, findings: list[str]
) -> str | None:
    """Return one required non-empty string field or record a finding.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    field
        Dotted path of the field inside the manifest.
    findings
        Mutable finding sink.

    Returns
    -------
    str or None
        The value when present and valid, otherwise ``None``.
    """
    node: Any = manifest
    for part in field.split("."):
        if not isinstance(node, dict) or part not in node:
            findings.append(f"{field}: missing required field")
            return None
        node = node[part]
    if not isinstance(node, str) or not node:
        findings.append(f"{field}: must be a non-empty string")
        return None
    return node


def _validate_configurations(
    manifest: dict[str, Any], findings: list[str]
) -> list[str]:
    """Validate the configuration list and return it.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    findings
        Mutable finding sink.

    Returns
    -------
    list[str]
        The declared configuration identifiers (possibly empty on failure).
    """
    value = manifest.get("configurations")
    if not isinstance(value, list) or not value:
        findings.append("configurations: must be a non-empty list")
        return []
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or (
            IDENTIFIER.fullmatch(item) is None
            and NAMESPACED_IDENTIFIER.fullmatch(item) is None
        ):
            findings.append(f"configurations: invalid identifier {item!r}")
            continue
        result.append(item)
    if len(result) != len(set(result)):
        findings.append("configurations: identifiers must be unique")
    if result != sorted(result):
        findings.append("configurations: identifiers must be sorted")
    return result


def _validate_boundary_invariants(
    manifest: dict[str, Any], findings: list[str]
) -> None:
    """Enforce the boundary rules that hold at every maturity state.

    The claims inventory stays empty until a claims contract exists, the
    adapter implementation stays null until the CONTROL adapter lane
    lands, the Studio state stays ``not_federated`` until federation
    gates pass, solver seams stay empty until the family migration gate
    proves an exact replacement, and the non-claims list never empties.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    findings
        Mutable finding sink.
    """
    if manifest.get("claims") != []:
        findings.append("claims: must be [] until a claims contract exists")
    adapter = manifest.get("control_adapter")
    if isinstance(adapter, dict) and adapter.get("implementation") is not None:
        findings.append(
            "control_adapter.implementation: must be null until the "
            "CONTROL adapter lane lands"
        )
    studio = manifest.get("studio_integration")
    if not isinstance(studio, dict) or studio.get("state") != "not_federated":
        findings.append(
            "studio_integration.state: must be not_federated until "
            "federation gates pass"
        )
    non_claims = manifest.get("non_claims")
    if not isinstance(non_claims, list) or not non_claims:
        findings.append("non_claims: must be a non-empty list")
    seams = manifest.get("fusion_solver_seams")
    if not isinstance(seams, dict) or seams.get("active") != []:
        findings.append(
            "fusion_solver_seams.active: must be [] until the family "
            "migration gate proves an exact replacement"
        )


def _validate_capabilities(
    manifest: dict[str, Any],
    maturity: str,
    manifest_dir: Path,
    findings: list[str],
) -> None:
    """Validate the populated capability inventory of an implemented state.

    Enforces the ratified capability item shape, identifier hygiene and
    uniqueness, implemented-state enumeration, evidence pointers that
    resolve to committed files, and the ADR 0002 ceiling rule: the
    repository-level maturity equals the highest per-capability state.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    maturity
        Repository-level evidence-maturity state.
    manifest_dir
        Directory the evidence pointers resolve against.
    findings
        Mutable finding sink.
    """
    capabilities = manifest.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities:
        findings.append(f"capabilities: must be a non-empty list at {maturity}")
        return
    allowed_keys = {
        "identifier",
        "evidence_maturity",
        "evidence_pointer",
        "contract_version",
    }
    implemented_states = EVIDENCE_STATES[1:]
    identifiers: list[str] = []
    highest = -1
    for index, item in enumerate(capabilities):
        if not isinstance(item, dict):
            findings.append(f"capabilities[{index}]: must be an object")
            continue
        unknown = sorted(set(item) - allowed_keys)
        if unknown:
            findings.append(f"capabilities[{index}]: unknown fields {unknown!r}")
        identifier = item.get("identifier")
        if not isinstance(identifier, str) or IDENTIFIER.fullmatch(identifier) is None:
            findings.append(
                f"capabilities[{index}].identifier: invalid identifier {identifier!r}"
            )
        else:
            identifiers.append(identifier)
        state = item.get("evidence_maturity")
        if state not in implemented_states:
            findings.append(
                f"capabilities[{index}].evidence_maturity: must be one of "
                f"{implemented_states!r}, got {state!r}"
            )
        else:
            highest = max(highest, EVIDENCE_STATES.index(state))
        pointer = item.get("evidence_pointer")
        if not isinstance(pointer, str) or not pointer:
            findings.append(
                f"capabilities[{index}].evidence_pointer: must be a non-empty string"
            )
        elif not (manifest_dir / pointer.split("#", maxsplit=1)[0]).is_file():
            findings.append(
                f"capabilities[{index}].evidence_pointer: no committed file "
                f"behind {pointer!r}"
            )
        contract = item.get("contract_version")
        if contract is not None and (not isinstance(contract, str) or not contract):
            findings.append(
                f"capabilities[{index}].contract_version: must be a "
                "non-empty string when present"
            )
    if len(identifiers) != len(set(identifiers)):
        findings.append("capabilities: identifiers must be unique")
    if highest >= 0 and EVIDENCE_STATES.index(maturity) != highest:
        findings.append(
            "evidence_maturity: must equal the highest capability state "
            f"{EVIDENCE_STATES[highest]!r} (ADR 0002 ceiling rule)"
        )


def _validate_safety(manifest: dict[str, Any], findings: list[str]) -> None:
    """Enforce the safety and authority boundary declarations.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    findings
        Mutable finding sink.
    """
    profile = manifest.get("spo_semantic_profile")
    if not isinstance(profile, dict):
        findings.append("spo_semantic_profile: missing required object")
    else:
        if profile.get("mode") != "review_only":
            findings.append("spo_semantic_profile.mode: must be review_only")
        if profile.get("actionable") is not False:
            findings.append("spo_semantic_profile.actionable: must be false")
        if profile.get("control_intent_contract") is not None:
            findings.append(
                "spo_semantic_profile.control_intent_contract: must be null"
            )
    adapter = manifest.get("control_adapter")
    if not isinstance(adapter, dict):
        findings.append("control_adapter: missing required object")
    elif adapter.get("direct_actuation") is not False:
        findings.append("control_adapter.direct_actuation: must be false")
    protection = manifest.get("machine_protection")
    if not isinstance(protection, dict):
        findings.append("machine_protection: missing required object")
    else:
        if protection.get("final_veto") != "independent":
            findings.append("machine_protection.final_veto: must be independent")
        statement = protection.get("statement")
        if not isinstance(statement, str) or not statement:
            findings.append("machine_protection.statement: must be a non-empty string")


def _validate_excluded_domains(manifest: dict[str, Any], findings: list[str]) -> None:
    """Validate the excluded-domain ownership table.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    findings
        Mutable finding sink.
    """
    value = manifest.get("excluded_domains")
    if not isinstance(value, list) or not value:
        findings.append("excluded_domains: must be a non-empty list")
        return
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            findings.append(f"excluded_domains[{index}]: must be an object")
            continue
        for key in ("domain", "owner"):
            field = entry.get(key)
            if not isinstance(field, str) or not field:
                findings.append(
                    f"excluded_domains[{index}].{key}: must be a non-empty string"
                )


def _validate_registry_pin(manifest: dict[str, Any], findings: list[str]) -> None:
    """Require the one registry release that this project uses.

    Version and digest count as one pair: a mixed pair names no release. A
    release that other projects use is told apart from a pair that does not
    exist, and both are refused.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    findings
        Mutable finding sink.
    """
    version = _require_string(manifest, "spo_registry.version", findings)
    digest = _require_string(manifest, "spo_registry.digest_sha256", findings)
    if digest is not None and HEX_DIGEST.fullmatch(digest) is None:
        findings.append(
            "spo_registry.digest_sha256: must be 64 lowercase hexadecimal characters"
        )
        digest = None
    source = _require_string(manifest, "spo_registry.source_path", findings)
    if source is not None and source != SPO_REGISTRY_SOURCE:
        findings.append(f"spo_registry.source_path: must be {SPO_REGISTRY_SOURCE}")
    if version is None or digest is None or (version, digest) == RECEIVER_RELEASE:
        return
    reason = OTHER_RELEASES.get((version, digest))
    if reason is None:
        findings.append(
            f"spo_registry: unrecognised pair: version {version!r} with digest "
            f"{digest} is no published release"
        )
    else:
        findings.append(
            f"spo_registry: wrong receiver: release {version} is not for "
            f"{RECEIVER_PROJECT}: {reason}"
        )


def release_configurations(record: Path) -> frozenset[str]:
    """Return the configuration identifiers of the release in a record.

    The digest covers every byte, so the content of an accepted record is the
    reviewed one and is not checked a second time. An alias of the registry is
    not an identifier.

    Parameters
    ----------
    record
        File with the canonical record of the release.

    Returns
    -------
    frozenset[str]
        The canonical configuration identifiers.

    Raises
    ------
    OSError
        If the file cannot be read.
    ValueError
        If the file holds other bytes than the reviewed release.
    """
    raw = record.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != RECEIVER_RELEASE[1]:
        raise ValueError(
            f"{record}: digest {digest} is not the one of the reviewed release "
            f"{RECEIVER_RELEASE[0]}"
        )
    return frozenset(item["identifier"] for item in json.loads(raw)["configurations"])


def _validate_receiver(
    manifest: dict[str, Any],
    configurations: list[str],
    record: Path,
    findings: list[str],
) -> None:
    """Require this project, its assigned configurations and their membership.

    Parameters
    ----------
    manifest
        Decoded manifest object.
    configurations
        Declared configuration identifiers.
    record
        File with the canonical record of the release.
    findings
        Mutable finding sink.
    """
    if manifest.get("project") != RECEIVER_PROJECT:
        findings.append(f"project: must be {RECEIVER_PROJECT!r}")
    if configurations != list(RECEIVER_CONFIGURATIONS):
        findings.append(
            f"configurations: must be exactly {list(RECEIVER_CONFIGURATIONS)!r}, "
            "the ones assigned to this project"
        )
    try:
        members = release_configurations(record)
    except (OSError, ValueError) as exc:
        findings.append(f"registry record: {exc}")
        return
    unknown = sorted(set(configurations) - members)
    if unknown:
        findings.append(
            f"configurations: {unknown!r} not in registry release {RECEIVER_RELEASE[0]}"
        )


def _kernel_owner_exclusions(manifest: dict[str, Any]) -> list[Any]:
    """Return exclusions that name the shared-kernel umbrella domain."""
    excluded = manifest.get("excluded_domains")
    if not isinstance(excluded, list):
        return []
    return [
        entry
        for entry in excluded
        if isinstance(entry, dict) and entry.get("domain") == KERNEL_UMBRELLA_DOMAIN
    ]


def _validate_kernel_library(manifest: dict[str, Any], findings: list[str]) -> None:
    """Validate the optional immutable shared-kernel pin and owner exclusion."""
    exclusions = _kernel_owner_exclusions(manifest)
    if "kernel_library" not in manifest:
        if exclusions:
            findings.append(
                "excluded_domains: shared-kernel owner exclusion requires "
                "a kernel_library pin"
            )
        return
    pin = manifest["kernel_library"]
    if not isinstance(pin, dict):
        findings.append("kernel_library: must be an object")
        return
    missing = sorted(KERNEL_LIBRARY_FIELDS - set(pin))
    if missing:
        findings.append(f"kernel_library: missing fields {missing!r}")
    unknown = sorted(set(pin) - KERNEL_LIBRARY_FIELDS)
    if unknown:
        findings.append(f"kernel_library: unknown fields {unknown!r}")
    if pin.get("distribution") != KERNEL_LIBRARY_DISTRIBUTION:
        findings.append(
            f"kernel_library.distribution: must be {KERNEL_LIBRARY_DISTRIBUTION!r}"
        )
    version = pin.get("version")
    if not isinstance(version, str) or PEP440_VERSION.fullmatch(version) is None:
        findings.append("kernel_library.version: invalid governed PEP 440 version")
    commit = pin.get("source_commit")
    if not isinstance(commit, str) or COMMIT_OBJECT.fullmatch(commit) is None:
        findings.append("kernel_library.source_commit: must be a 40-hex commit object")
    digest = pin.get("inventory_sha256")
    if not isinstance(digest, str) or HEX_DIGEST.fullmatch(digest) is None:
        findings.append(
            "kernel_library.inventory_sha256: must be 64 lowercase "
            "hexadecimal characters"
        )
    kernels = pin.get("kernels")
    if not isinstance(kernels, list) or not kernels:
        findings.append("kernel_library.kernels: must be a non-empty list")
    else:
        names: list[str] = []
        for item in kernels:
            if not isinstance(item, str) or IDENTIFIER.fullmatch(item) is None:
                findings.append(f"kernel_library.kernels: invalid identifier {item!r}")
                continue
            names.append(item)
        if len(names) != len(set(names)) or names != sorted(names):
            findings.append(
                "kernel_library.kernels: identifiers must be unique and sorted"
            )
    if exclusions != [{"domain": KERNEL_UMBRELLA_DOMAIN, "owner": KERNEL_OWNER}]:
        findings.append(
            "excluded_domains: a kernel_library consumer must contain exactly "
            "one shared-kernel exclusion owned by SCPN-REACTOR-KERNELS"
        )


def _validate_map_topology(
    machine_map: dict[str, Any], findings: list[str]
) -> tuple[list[Any], list[Any], dict[str, Any], dict[str, Any]]:
    """Validate the family-map schema and disjoint device/library classes."""
    if machine_map.get("schema_version") != FAMILY_MAP_SCHEMA_VERSION:
        findings.append(f"map: schema_version must be {FAMILY_MAP_SCHEMA_VERSION!r}")
    planned = machine_map.get("planned_repositories")
    existing = machine_map.get("existing_repositories")
    shared = machine_map.get("shared_library_projects")
    assignments = machine_map.get("configuration_assignments")
    if not isinstance(planned, list):
        findings.append("map: planned_repositories must be a list")
        planned = []
    if not isinstance(existing, list):
        findings.append("map: existing_repositories must be a list")
        existing = []
    if not isinstance(shared, dict):
        findings.append("map: shared_library_projects must be an object")
        shared = {}
    if shared != {KERNEL_OWNER: KERNEL_LIBRARY_BOUNDARY}:
        findings.append(
            "map: shared_library_projects must contain only the exact "
            "SCPN-REACTOR-KERNELS boundary"
        )
    device_names = [*planned, *existing]
    if len(device_names) != len(set(device_names)):
        findings.append("map: device repository classes must be disjoint and unique")
    overlap = sorted(set(device_names) & set(shared))
    if overlap:
        findings.append(f"map: shared-library/device class overlap {overlap!r}")
    if not isinstance(assignments, dict):
        findings.append("map: configuration_assignments must be an object")
        assignments = {}
    assigned_shared = sorted(
        identifier for identifier, owner in assignments.items() if owner in shared
    )
    if assigned_shared:
        findings.append(
            f"map: shared libraries cannot own configurations {assigned_shared!r}"
        )
    return planned, existing, shared, assignments


def _receiver_map_block(
    machine_map: dict[str, Any], assignments: dict[str, Any], findings: list[str]
) -> str:
    """Return the block of the map that carries the release of this project.

    The extension block names the extension configurations, which are the
    assigned identifiers with a namespace, and each of their owners once. Every
    other device takes its release from the source registry.

    Parameters
    ----------
    machine_map
        Decoded machine map.
    assignments
        Owner of every configuration identifier.
    findings
        Mutable finding sink.

    Returns
    -------
    str
        Name of the block.
    """
    extension = machine_map.get("pending_registry_extension")
    if extension is None:
        return "source_registry"
    if not isinstance(extension, dict):
        findings.append("map: pending_registry_extension must be an object")
        return "source_registry"
    identifiers = sorted(name for name in assignments if ":" in name)
    if extension.get("extension_identifiers") != identifiers:
        findings.append(f"map: extension_identifiers must be {identifiers!r}")
    owners = sorted({str(assignments[name]) for name in identifiers})
    consumers = extension.get("consumers_pinning_this_release")
    if not isinstance(consumers, list):
        consumers = []
    if sorted(str(name) for name in consumers) != owners:
        findings.append(
            "map: consumers_pinning_this_release must name each owner of an "
            f"extension once: {owners!r}"
        )
    if RECEIVER_PROJECT in consumers:
        return "pending_registry_extension"
    return "source_registry"


def _cross_check_map(map_path: Path, findings: list[str]) -> None:
    """Prove that the portfolio machine map agrees with the reviewed constants.

    The manifest is compared with the same constants, so a map and a manifest
    that were changed together are both refused.

    Parameters
    ----------
    map_path
        Canonical machine map location.
    findings
        Mutable finding sink.
    """
    try:
        machine_map = load_json_object(map_path)
    except (OSError, ValueError) as exc:
        findings.append(f"map: cannot load {map_path}: {exc}")
        return
    planned, existing, _, assignments = _validate_map_topology(machine_map, findings)
    if RECEIVER_PROJECT not in [*planned, *existing]:
        findings.append(f"map: project {RECEIVER_PROJECT!r} is not a mapped repository")
        return
    own = list(RECEIVER_CONFIGURATIONS)
    assigned = sorted(
        identifier
        for identifier, owner in assignments.items()
        if owner == RECEIVER_PROJECT
    )
    if own != assigned:
        findings.append(f"map: configurations {own!r} != assigned {assigned!r}")
    block = _receiver_map_block(machine_map, assignments, findings)
    if block != RECEIVER_MAP_BLOCK:
        findings.append(
            f"map: the release of {RECEIVER_PROJECT} must come from "
            f"{RECEIVER_MAP_BLOCK}, not from {block}"
        )
    release = machine_map.get(block)
    if not isinstance(release, dict):
        findings.append(f"map: {block} must be an object")
        return
    version, digest = RECEIVER_RELEASE
    if release.get("version") != version:
        findings.append(
            f"map: registry version {version!r} != map {release.get('version')!r}"
        )
    if release.get("digest_sha256") != digest:
        findings.append("map: registry digest does not match the machine map")


def validate_manifest(
    manifest_path: Path, map_path: Path | None, *, record: Path = RELEASE_RECORD
) -> list[str]:
    """Validate one reactor-domain manifest and return the findings.

    Parameters
    ----------
    manifest_path
        Manifest file to validate.
    map_path
        Optional canonical machine map for the ecosystem cross-check.
    record
        File with the canonical record of the registry release. Only the
        reviewed bytes are accepted, so another place cannot select another
        release.

    Returns
    -------
    list[str]
        Human-readable findings; empty when the manifest is valid.
    """
    findings: list[str] = []
    try:
        manifest = load_json_object(manifest_path)
    except (OSError, ValueError) as exc:
        return [f"manifest: {exc}"]
    if manifest.get("schema") != SCHEMA:
        findings.append(f"schema: must be {SCHEMA!r}")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        findings.append(f"schema_version: must be {SCHEMA_VERSION!r}")
    _require_string(manifest, "project", findings)
    _require_string(manifest, "device_family", findings)
    _require_string(manifest, "confinement_family", findings)
    _require_string(manifest, "research_group.display_name", findings)
    group = _require_string(manifest, "research_group.coordination_identity", findings)
    if group is not None and group != GROUP_IDENTITY:
        findings.append(
            f"research_group.coordination_identity: must be {GROUP_IDENTITY!r}"
        )
    if manifest.get("license") != LICENSE_IDENTIFIER:
        findings.append(f"license: must be {LICENSE_IDENTIFIER!r}")
    maturity = manifest.get("evidence_maturity")
    _validate_boundary_invariants(manifest, findings)
    if maturity not in EVIDENCE_STATES:
        findings.append(f"evidence_maturity: unknown state {maturity!r}")
    elif maturity == "architecture_only":
        if manifest.get("capabilities") != []:
            findings.append("capabilities: must be [] at architecture_only")
    else:
        _validate_capabilities(manifest, maturity, manifest_path.parent, findings)
    owned = manifest.get("owned_domains")
    if not isinstance(owned, list) or not owned:
        findings.append("owned_domains: must be a non-empty list")
    _validate_excluded_domains(manifest, findings)
    configurations = _validate_configurations(manifest, findings)
    _validate_receiver(manifest, configurations, record, findings)
    _validate_registry_pin(manifest, findings)
    _validate_safety(manifest, findings)
    _validate_kernel_library(manifest, findings)
    if map_path is not None:
        _cross_check_map(map_path, findings)
    return findings


def main(argv: list[str] | None = None) -> int:
    """Run the reactor-domain validator command-line interface.

    Parameters
    ----------
    argv
        Argument vector; ``None`` reads ``sys.argv``.

    Returns
    -------
    int
        ``0`` when the manifest is valid, ``1`` otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument(
        "--map",
        type=Path,
        default=None,
        help="canonical portfolio machine map for the ecosystem cross-check",
    )
    args = parser.parse_args(argv)
    findings = validate_manifest(args.manifest, args.map)
    if findings:
        print(f"reactor-domain: FAIL findings={len(findings)}")
        for finding in findings:
            print(f"- {finding}")
        return 1
    print("reactor-domain: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
