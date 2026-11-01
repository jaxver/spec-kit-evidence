"""Deterministic mapping proposal tests: harvest ID + test pairs from docs."""

from pathlib import Path

from spec_evidence.propose import propose_mapping

SPEC = """\
# Feature Specification: demo

## Requirements *(mandatory)*

- **FR-001**: One MUST hold.
- **FR-002**: Two MUST hold.
- **FR-003**: Three MUST hold.
"""

PLAN = """\
# Plan

- **FR-001**: verifie le contrat : `tests/test_contrat.py::test_contrat`
- **FR-002**: export stable : `tests/test_export.py`
- SC-001 : gate `tools/check_schema.py --check`
- Ligne sans identite : `tests/test_autre.py::test_orphelin`
"""

COMMIT = "cafe1234567890"


def build_repo(tmp_path: Path) -> Path:
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(SPEC)
    (tmp_path / "specs" / "demo" / "plan.md").write_text(PLAN)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_contrat.py").write_text("def test_contrat():\n    pass\n")
    (tmp_path / "tests" / "test_export.py").write_text("def test_export():\n    pass\n")
    (tmp_path / "tools").mkdir(parents=True, exist_ok=True)
    (tmp_path / "tools" / "check_schema.py").write_text("")
    return tmp_path


def collect(repo_root: Path) -> set[str]:
    return {
        "tests/test_contrat.py::test_contrat",
        "tests/test_export.py::test_export",
    }


def test_pairs_id_and_test_on_same_line(tmp_path):
    proposal = propose_mapping(build_repo(tmp_path), "demo", collect_pytest=collect)
    fr1 = proposal.mappings["FR-001"]
    assert any(
        v.kind == "pytest" and v.selector == "tests/test_contrat.py::test_contrat"
        for v in fr1
    )
    fr2 = proposal.mappings["FR-002"]
    assert any(v.selector == "tests/test_export.py::test_export" for v in fr2)


def test_validator_ref_paired_with_id(tmp_path):
    proposal = propose_mapping(build_repo(tmp_path), "demo", collect_pytest=collect)
    sc1 = proposal.mappings["SC-001"]
    assert any(
        v.kind == "validator" and v.selector == "tools/check_schema.py --check"
        for v in sc1
    )


def test_line_without_id_is_ignored(tmp_path):
    proposal = propose_mapping(build_repo(tmp_path), "demo", collect_pytest=collect)
    # test_autre.py is cited on no ID line: it never reaches the proposal
    all_selectors = [
        v.selector for vs in proposal.mappings.values() for v in vs
    ]
    assert all("test_autre.py" not in s for s in all_selectors)


def test_file_ref_expands_to_node_ids(tmp_path):
    root = build_repo(tmp_path)
    (root / "specs" / "demo" / "plan.md").write_text(
        "# Plan\n\n- **FR-002**: export stable : `tests/test_export.py`\n"
    )
    proposal = propose_mapping(root, "demo", collect_pytest=collect)
    fr2 = proposal.mappings["FR-002"]
    assert any(
        v.kind == "pytest" and v.selector == "tests/test_export.py::test_export"
        for v in fr2
    )


def test_unlinked_requirements_listed(tmp_path):
    root = build_repo(tmp_path)
    # Drop the plan line linking FR-002: only FR-001 and SC-001 stay linked
    (root / "specs" / "demo" / "plan.md").write_text(
        "# Plan\n\n- **FR-001**: verifie : `tests/test_contrat.py::test_contrat`\n"
    )
    proposal = propose_mapping(root, "demo", collect_pytest=collect)
    assert "FR-002" in proposal.unlinked
    assert "FR-001" not in proposal.unlinked


def test_proposal_is_deterministic(tmp_path):
    root = build_repo(tmp_path)
    one = propose_mapping(root, "demo", collect_pytest=collect)
    two = propose_mapping(root, "demo", collect_pytest=collect)
    assert one.mappings == two.mappings
    assert one.unlinked == two.unlinked
