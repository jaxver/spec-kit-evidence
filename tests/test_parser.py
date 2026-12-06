"""Parser contract tests against the synthetic spec-forms fixture."""

from pathlib import Path

import pytest

from spec_evidence.parser import is_valid_requirement_id, parse_requirements

FIXTURE = Path(__file__).parent / "fixtures" / "spec-forms.md"


@pytest.fixture(scope="module")
def requirements():
    return parse_requirements(FIXTURE)


def by_id(requirements, requirement_id):
    return [r for r in requirements if r.requirement_id == requirement_id]


def test_parses_all_functional_requirements(requirements):
    frs = [r.requirement_id for r in requirements if r.kind == "fr"]
    assert frs == ["FR-001", "FR-002", "FR-003"]


def test_parses_success_criteria(requirements):
    scs = [r.requirement_id for r in requirements if r.kind == "sc"]
    assert scs == ["SC-001"]


def test_parses_every_acceptance_scenario_form(requirements):
    scenarios = sorted(
        r.requirement_id for r in requirements if r.kind == "scenario"
    )
    expected = sorted(
        ["US1/AC1", "US1/AC2"]  # bold marker, numbered items
        + ["US2/AC1", "US2/AC2"]  # heading marker, numbered items
        + ["US3/AC1", "US3/AC2"]  # bold marker, bulleted Given items
    )
    assert scenarios == expected


def test_requirements_are_deduplicated(requirements):
    ids = [r.requirement_id for r in requirements]
    assert len(ids) == len(set(ids)) == 10


def test_prose_references_are_not_requirements(requirements):
    """'the older rule FR-004 applies' is a mention, not a definition."""
    ids = [r.requirement_id for r in requirements]
    assert "FR-004" not in ids
    assert ids.count("FR-002") == 1


def test_captures_requirement_text(requirements):
    (fr1,) = by_id(requirements, "FR-001")
    assert fr1.text == "The system MUST publish a catalogue."


def test_captures_scenario_text(requirements):
    (ac1,) = by_id(requirements, "US1/AC1")
    assert "readers see it" in ac1.text


def test_requirements_in_file_order(requirements):
    frs = [r for r in requirements if r.kind == "fr"]
    assert frs[0].requirement_id == "FR-001"
    assert next(r for r in requirements if r.kind == "scenario").requirement_id == "US1/AC1"


def test_source_is_the_spec_file(requirements):
    assert all(r.source == FIXTURE for r in requirements)


def test_missing_spec_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        parse_requirements(tmp_path / "nope" / "spec.md")


def test_plain_non_bold_definition_ids(tmp_path):
    """Older specs use '- FR-001: text' without bold markers."""
    spec = tmp_path / "spec.md"
    spec.write_text(
        "## Functional Requirements\n\n"
        "- FR-001: System MUST do X.\n"
        "- FR-002: System MUST do Y.\n"
    )
    reqs = parse_requirements(spec)
    assert [r.requirement_id for r in reqs] == ["FR-001", "FR-002"]
    assert reqs[0].text == "System MUST do X."


def test_acceptance_marker_with_inner_colon(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text(
        "### User Story 1 - story (Priority: P1)\n\n"
        "**Acceptance Scenarios:**\n\n"
        "1. **Given** x, **When** y, **Then** z.\n"
    )
    reqs = parse_requirements(spec)
    assert [r.requirement_id for r in reqs] == ["US1/AC1"]


def test_acceptance_marker_as_heading(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text(
        "### User Story 2 - story (Priority: P1)\n\n"
        "## Acceptance Scenarios\n\n"
        "1. Given x, when y, then z.\n"
        "2. Given a, when b, then c.\n"
    )
    reqs = parse_requirements(spec)
    assert [r.requirement_id for r in reqs] == ["US2/AC1", "US2/AC2"]


def test_numberless_user_story_is_story_one(tmp_path):
    """Specs with a bare '## User Story' heading and numbered acceptance scenarios."""
    spec = tmp_path / "spec.md"
    spec.write_text(
        "## User Story\n\n"
        "As a race engineer, I need X.\n\n"
        "## Acceptance Scenarios\n\n"
        "1. Given x, when y, then z.\n"
        "2. Given a, when b, then c.\n"
    )
    reqs = parse_requirements(spec)
    assert [r.requirement_id for r in reqs] == ["US1/AC1", "US1/AC2"]


def test_user_stories_heading_is_not_a_story(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text(
        "## User Stories & Testing\n\n"
        "### User Story 1 - story (Priority: P1)\n\n"
        "**Acceptance Scenarios**:\n\n"
        "1. **Given** x, **When** y, **Then** z.\n"
    )
    reqs = parse_requirements(spec)
    assert [r.requirement_id for r in reqs] == ["US1/AC1"]


def test_bulleted_given_scenarios_are_numbered_by_position(tmp_path):
    """Specs list scenarios as '- Given ...' bullets."""
    spec = tmp_path / "spec.md"
    spec.write_text(
        "## User Story\n\n"
        "As a race engineer, I need X.\n\n"
        "## Acceptance Scenarios\n\n"
        "- Given a selected car, the projection returns elapsed time.\n"
        "- Given pit-in mode, the projection returns time since pit entry.\n"
        "- Given missing input, the projection returns Unavailable.\n"
    )
    reqs = parse_requirements(spec)
    assert [r.requirement_id for r in reqs] == ["US1/AC1", "US1/AC2", "US1/AC3"]
    assert "elapsed time" in reqs[0].text


def test_letter_suffixed_requirement_ids(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("- **FR-009a**: Required behavior.\n- SC-002b: Success criterion.\n")
    assert [r.requirement_id for r in parse_requirements(spec)] == ["FR-009a", "SC-002b"]
    assert is_valid_requirement_id("FR-009a")
    assert is_valid_requirement_id("SC-002b")
    assert not is_valid_requirement_id("FR-009ab")
    assert not is_valid_requirement_id("FR-009A")
