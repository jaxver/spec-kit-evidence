"""Load and validate feature-scoped trace mapping files (``trace.yaml``).

Contract (DESIGN.md, property 3): the mapping names exact test selectors; the
validator independently confirms referenced tests exist. Agent-proposed
mappings are never trusted without re-validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from spec_evidence.parser import is_valid_requirement_id

VERIFICATION_KINDS = frozenset({"pytest", "xunit", "validator", "uijourney", "manual"})


@dataclass(frozen=True)
class Verification:
    kind: str  # one of VERIFICATION_KINDS
    selector: str  # exact test selector / validator command / journey ref
    note: str = ""


@dataclass(frozen=True)
class RequirementMapping:
    requirement_id: str
    verifies: tuple[Verification, ...] = field(default_factory=tuple)


class MappingError(ValueError):
    """The mapping file is malformed: unknown kind, bad ID, or wrong shape."""


def load_mapping(trace_yaml: Path) -> list[RequirementMapping]:
    """Parse a ``trace.yaml`` mapping file.

    Unknown kinds or malformed entries are errors, not warnings. Returns one
    ``RequirementMapping`` per requirement, in file order.
    """
    try:
        raw = yaml.safe_load(trace_yaml.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise MappingError(f"{trace_yaml}: invalid YAML: {exc}") from exc

    if not isinstance(raw, dict) or "requirements" not in raw:
        raise MappingError(f"{trace_yaml}: missing 'requirements' mapping")

    requirements = raw["requirements"]
    if not isinstance(requirements, dict):
        raise MappingError(f"{trace_yaml}: 'requirements' must be a mapping")

    mappings: list[RequirementMapping] = []
    for requirement_id, entry in requirements.items():
        requirement_id = str(requirement_id)
        if not is_valid_requirement_id(requirement_id):
            raise MappingError(
                f"{trace_yaml}: malformed requirement id {requirement_id!r}"
            )
        mappings.append(
            RequirementMapping(
                requirement_id,
                _load_verifications(trace_yaml, requirement_id, entry),
            )
        )
    return mappings


def _load_verifications(
    trace_yaml: Path, requirement_id: str, entry: Any
) -> tuple[Verification, ...]:
    if not isinstance(entry, dict):
        raise MappingError(
            f"{trace_yaml}: {requirement_id}: entry must be a mapping"
        )
    verifies = entry.get("verifies")
    if not isinstance(verifies, list) or not verifies:
        raise MappingError(
            f"{trace_yaml}: {requirement_id}: 'verifies' must be a non-empty list"
        )

    verifications: list[Verification] = []
    for i, item in enumerate(verifies):
        where = f"{trace_yaml}: {requirement_id}: verifies[{i}]"
        if not isinstance(item, dict):
            raise MappingError(f"{where}: must be a mapping, got {item!r}")
        kind = item.get("kind")
        if kind not in VERIFICATION_KINDS:
            raise MappingError(
                f"{where}: unknown kind {kind!r} (expected one of "
                f"{sorted(VERIFICATION_KINDS)})"
            )
        selector = item.get("selector")
        if not isinstance(selector, str) or not selector.strip():
            raise MappingError(f"{where}: missing 'selector'")
        note = item.get("note", "")
        if not isinstance(note, str):
            raise MappingError(f"{where}: 'note' must be a string")
        verifications.append(Verification(kind, selector, note))
    return tuple(verifications)
