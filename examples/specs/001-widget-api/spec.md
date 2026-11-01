# Feature Specification: Widget API

**Feature**: 001-widget-api

## Requirements

- **FR-001**: The API MUST create a widget from a unique name.
- **FR-002**: Widget names MUST be unique within a catalogue.
- **FR-003**: The API MUST export the catalogue as CSV.
- **FR-004**: Every change to a widget MUST be recorded in the audit trail.
- **FR-005**: The API MUST delete widgets that no other record references.

### Success Criteria

- **SC-001**: A catalogue of 10,000 widgets exports in under 5 seconds.

## User Scenarios & Testing

### User Story 1 - Create widgets (Priority: P1)

An operator adds widgets to the catalogue.

**Acceptance Scenarios**:

1. **Given** an empty catalogue, **When** an operator creates "bolt", **Then** the catalogue lists "bolt".
