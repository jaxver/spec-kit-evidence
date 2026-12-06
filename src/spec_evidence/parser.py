"""Parse requirement identifiers out of ``specs/<feature>/spec.md``.

Contract (DESIGN.md, property 1): tolerate the existing free-form spec style —
headings, tables, bullet lists. No spec rewriting is ever required.

Identifiers: ``FR-###`` and ``SC-###`` (optionally with one lowercase suffix),
and acceptance scenarios ``US<n>/AC<m>``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Definition form: an ID marker starting a line (optionally after a bullet or
# numbered-list prefix), bold optional, followed by a colon/dash and the
# requirement text. Prose mentions ("see FR-022 in another spec", "FR-015 (option B)",
# "the threshold in SC-009") never start a line this way.
_DEFINITION_RE = re.compile(
    r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\*\*)?(FR-\d+[a-z]?|SC-\d+[a-z]?)(?:\*\*)?\s*[:\-–—]\s*(.*)$"
)
_USER_STORY_RE = re.compile(r"^#+\s*User Story\b\s*(\d+)?", re.IGNORECASE)
# Marker forms seen in the wild: "**Acceptance Scenarios**:",
# "**Acceptance Scenarios:**", "## Acceptance Scenarios".
_ACCEPTANCE_MARKER_RE = re.compile(
    r"^#{0,6}\s*\**\s*Acceptance Scenarios\b[\s:*]*$", re.IGNORECASE
)
_NUMBERED_ITEM_RE = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
# Bulleted scenario style (scoreboard-core specs): "- Given x, when y, then z."
# Numbered by position within the marker block, continuing after any numbered item.
_BULLET_GIVEN_RE = re.compile(r"^\s*-\s+(Given\b.*)$", re.IGNORECASE)


@dataclass(frozen=True)
class Requirement:
    requirement_id: str
    kind: str  # "fr" | "sc" | "scenario"
    text: str  # captured requirement text for report rendering
    source: Path  # spec file the requirement was parsed from


def parse_requirements(spec_path: Path) -> list[Requirement]:
    """Extract requirements from one spec file, deduplicated, in file order.

    Defined requirements (``**FR-001**: ...`` / ``**SC-001**: ...`` bullets) and
    acceptance scenarios (numbered ``**Given**`` items under a user story's
    ``**Acceptance Scenarios**`` marker, identified as ``US<n>/AC<m>``).
    """
    text = spec_path.read_text(encoding="utf-8")
    found: dict[str, Requirement] = {}

    current_story: int | None = None
    in_acceptance = False
    bullet_ac = 0

    for line in text.splitlines():
        if _ACCEPTANCE_MARKER_RE.match(line.strip()):
            in_acceptance = True
            bullet_ac = 0
            continue

        if line.startswith("#"):
            story = _USER_STORY_RE.match(line)
            if story:
                current_story = int(story.group(1) or 1)
            in_acceptance = False
            bullet_ac = 0
            continue

        definition = _DEFINITION_RE.match(line)
        if definition:
            requirement_id, body = definition.group(1), definition.group(2).strip()
            kind = "fr" if requirement_id.startswith("FR-") else "sc"
            found.setdefault(
                requirement_id,
                Requirement(requirement_id, kind, body, spec_path),
            )
            continue

        numbered = _NUMBERED_ITEM_RE.match(line)
        if in_acceptance and current_story is not None and numbered:
            requirement_id = f"US{current_story}/AC{numbered.group(1)}"
            bullet_ac = int(numbered.group(1))
            found.setdefault(
                requirement_id,
                Requirement(
                    requirement_id,
                    "scenario",
                    numbered.group(2).strip(),
                    spec_path,
                ),
            )
            continue

        bullet = _BULLET_GIVEN_RE.match(line)
        if in_acceptance and current_story is not None and bullet:
            bullet_ac += 1
            requirement_id = f"US{current_story}/AC{bullet_ac}"
            found.setdefault(
                requirement_id,
                Requirement(
                    requirement_id,
                    "scenario",
                    bullet.group(1).strip(),
                    spec_path,
                ),
            )

    return list(found.values())


def feature_dir(repo_root: Path, feature: str) -> Path:
    """Resolve ``specs/<feature>`` under the repository root."""
    path = repo_root / "specs" / feature
    if not path.is_dir():
        raise FileNotFoundError(f"unknown feature directory: {path}")
    return path

_REQUIREMENT_ID_RE = re.compile(r"^(?:FR-\d+[a-z]?|SC-\d+[a-z]?|US\d+/AC\d+)$")


def is_valid_requirement_id(requirement_id: str) -> bool:
    """True when ``requirement_id`` is a well-formed FR/SC/acceptance-scenario ID."""
    return _REQUIREMENT_ID_RE.match(requirement_id) is not None
