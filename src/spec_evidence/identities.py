"""Spec identity checks: requirements are keyed, references resolve.

Pre-commit role: run over changed features so identity gaps (a spec without
FR/SC/US-AC keys, or a reference to an ID that exists nowhere) are flagged at
authoring time, before mappings and coverage work build on sand.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from spec_evidence.parser import feature_dir, parse_requirements

# ID-shaped tokens anywhere in prose: FR-###, SC-###, US<n>/AC<m>.
_ID_TOKEN_RE = re.compile(r"\bFR-\d+[a-z]?\b|\bSC-\d+[a-z]?\b|\bUS\d+/AC\d+\b")


@dataclass
class IdentityReport:
    feature: str
    requirement_count: int
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def check_identities(repo_root: Path, features: list[str]) -> list[IdentityReport]:
    """Check each feature's spec for keyed requirements and resolvable IDs.

    Failures: no keyed requirements at all, a referenced ID defined in no spec,
    or a missing spec.md. Warnings: references satisfied by *another* feature's
    spec (visible cross-spec coupling, e.g. spec 002's SC-005 -> spec 001's SC-009).
    """
    repo_root = Path(repo_root)
    index = _definition_index(repo_root)
    reports: list[IdentityReport] = []
    for feature in features:
        reports.append(_check_one(repo_root, feature, index))
    return reports


def _check_one(
    repo_root: Path, feature: str, index: dict[str, set[str]]
) -> IdentityReport:
    problems: list[str] = []
    warnings: list[str] = []
    try:
        spec_dir = feature_dir(repo_root, feature)
    except FileNotFoundError as exc:
        return IdentityReport(feature, 0, [str(exc)])

    spec_path = spec_dir / "spec.md"
    if not spec_path.is_file():
        return IdentityReport(feature, 0, [f"{spec_path}: spec.md missing"])

    requirements = parse_requirements(spec_path)
    if not requirements:
        problems.append(
            f"{spec_path}: no keyed requirements (FR-/SC-/US-AC ids) found; "
            "add identities so mappings and coverage can key onto them"
        )

    defined = {r.requirement_id for r in requirements}
    text = spec_path.read_text(encoding="utf-8")
    for token in sorted(set(_ID_TOKEN_RE.findall(text)) - defined):
        elsewhere = index.get(token, set()) - {feature}
        if elsewhere:
            named = ", ".join(sorted(f"specs/{f}" for f in elsewhere))
            warnings.append(
                f"{token} referenced but defined only in {named} (cross-spec coupling)"
            )
        else:
            problems.append(
                f"{token} referenced in {spec_path.name} but not defined in any spec "
                "under specs/"
            )
    return IdentityReport(feature, len(requirements), problems, warnings)


def _definition_index(repo_root: Path) -> dict[str, set[str]]:
    """Map every requirement ID to the features whose spec defines it."""
    index: dict[str, set[str]] = {}
    specs_root = repo_root / "specs"
    if not specs_root.is_dir():
        return index
    for spec in sorted(specs_root.glob("*/spec.md")):
        for requirement in parse_requirements(spec):
            index.setdefault(requirement.requirement_id, set()).add(
                spec.parent.name
            )
    return index
