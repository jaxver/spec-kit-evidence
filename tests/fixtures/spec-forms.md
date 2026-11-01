# Feature Specification: Spec Forms Fixture

**Feature**: 042-spec-forms

## Requirements

- **FR-001**: The system MUST publish a catalogue.
- **FR-002**: The system MUST refuse drafts to readers.
- FR-003: Plain bullets without bold markers are accepted.

Scope note: the older rule FR-004 applies to archived catalogues.

### Success Criteria

- **SC-001**: Publishing completes within 5 seconds.

## User Scenarios & Testing

### User Story 1 - Publish a catalogue (Priority: P1)

Operators publish the catalogue for readers.

**Acceptance Scenarios**:

1. **Given** a draft catalogue, **When** an operator publishes it, **Then** readers see it.
2. **Given** a published catalogue, **When** an operator publishes it again, **Then** a new version is recorded.

### User Story 2 - Refuse drafts (Priority: P2)

Readers must never see unpublished drafts.

## Acceptance Scenarios

1. Given a draft, when a reader asks for it, then the request is refused.
2. Given a published catalogue, when a reader asks for it, then the request succeeds.

### User Story 3 - Search (Priority: P3)

Readers search published catalogues.

**Acceptance Scenarios**:

- Given a search term, the results list matching catalogues.
- Given no match, the results list is empty.
