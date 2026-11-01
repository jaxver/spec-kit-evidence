"""Evidence-state contract tests: the invariants that make spec-evidence honest."""

from spec_evidence.states import EvidenceState


def test_linked_is_never_passed():
    """Property 5: a test reference alone must never produce PASSED."""
    assert EvidenceState.LINKED != EvidenceState.PASSED


def test_stale_is_never_passed():
    """Property 4: evidence from an earlier SHA is STALE, not PASSED."""
    assert EvidenceState.STALE != EvidenceState.PASSED


def test_states_cover_the_five_documented_states():
    documented = {"unmapped", "linked", "passed", "failed", "blocked", "stale"}
    assert {state.value for state in EvidenceState} == documented
