"""Mapping-loader contract tests: valid and invalid trace.yaml fixtures."""

from pathlib import Path

import pytest

from spec_evidence.mapping import MappingError, load_mapping

FIXTURES = Path(__file__).parent / "fixtures"


def write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "trace.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def test_loads_valid_mapping(tmp_path):
    path = write(
        tmp_path,
        """\
requirements:
  FR-001:
    verifies:
      - kind: pytest
        selector: "tests/test_contract_parity.py::test_openapi_matches_generation"
      - kind: validator
        selector: "tools/check_schema.py --check"
  SC-002:
    verifies:
      - kind: xunit
        selector: "FullyQualifiedName~CatalogueContractTests"
      - kind: uijourney
        selector: "journeys.yaml#journey=checkout-close"
  US1/AC2:
    verifies:
      - kind: xunit
        selector: "FullyQualifiedName~SerializationTests"
        note: "needs a Windows runner"
""",
    )
    mappings = {m.requirement_id: m for m in load_mapping(path)}
    assert set(mappings) == {"FR-001", "SC-002", "US1/AC2"}
    fr1 = mappings["FR-001"]
    assert [v.kind for v in fr1.verifies] == ["pytest", "validator"]
    assert fr1.verifies[0].selector.startswith("tests/test_contract_parity.py")
    assert mappings["US1/AC2"].verifies[0].note == "needs a Windows runner"


def test_empty_requirements_is_valid(tmp_path):
    path = write(tmp_path, "requirements: {}\n")
    assert load_mapping(path) == []


def test_unknown_kind_is_an_error(tmp_path):
    path = write(
        tmp_path,
        "requirements:\n  FR-001:\n    verifies:\n      - kind: jest\n        selector: x\n",
    )
    with pytest.raises(MappingError, match="jest"):
        load_mapping(path)


def test_missing_selector_is_an_error(tmp_path):
    path = write(tmp_path, "requirements:\n  FR-001:\n    verifies:\n      - kind: pytest\n")
    with pytest.raises(MappingError, match="selector"):
        load_mapping(path)


def test_malformed_requirement_id_is_an_error(tmp_path):
    for bad_id in ("FR1", "REQ-1", "US1/AC", "fr-001"):
        path = write(tmp_path, f"requirements:\n  {bad_id}:\n    verifies:\n      - kind: manual\n        selector: review\n")
        with pytest.raises(MappingError, match=bad_id):
            load_mapping(path)


def test_missing_requirements_key_is_an_error(tmp_path):
    path = write(tmp_path, "something: else\n")
    with pytest.raises(MappingError, match="requirements"):
        load_mapping(path)


def test_verifies_not_a_list_is_an_error(tmp_path):
    path = write(tmp_path, "requirements:\n  FR-001:\n    verifies: pytest\n")
    with pytest.raises(MappingError, match="verifies"):
        load_mapping(path)


def test_verification_entry_not_a_dict_is_an_error(tmp_path):
    path = write(tmp_path, "requirements:\n  FR-001:\n    verifies:\n      - just-a-string\n")
    with pytest.raises(MappingError, match="just-a-string"):
        load_mapping(path)


def test_invalid_yaml_is_an_error(tmp_path):
    path = write(tmp_path, "requirements: [unclosed\n")
    with pytest.raises(MappingError):
        load_mapping(path)


def test_missing_file_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_mapping(tmp_path / "trace.yaml")
