"""Evidence states separating linked, executed, and verified outcomes."""

from __future__ import annotations

from enum import Enum


class EvidenceState(str, Enum):
    """The six states a requirement's verification can be in.

    A test reference alone must never produce ``PASSED`` — see DESIGN.md,
    property 5.
    """

    UNMAPPED = "unmapped"  # no verification identified
    LINKED = "linked"  # manual verification only: referenced, never proven by an artifact
    PASSED = "passed"  # matching verification passed on the target commit
    FAILED = "failed"  # verification executed and failed
    BLOCKED = "blocked"  # no artifact, not run, or excluded by design
    STALE = "stale"  # evidence belongs to an earlier revision
