"""Check contract tests: IDs valid, mapping references resolve, loud failures."""

from pathlib import Path

from spec_evidence.check import check_feature

SPEC = """\
# Feature Specification: demo

### User Story 1 - story (Priority: P1)

**Acceptance Scenarios**:

1. **Given** x, **When** y, **Then** z.

## Requirements *(mandatory)*

- **FR-001**: Something MUST hold.
"""

TRACE = """\
requirements:
  FR-001:
    verifies:
      - kind: pytest
        selector: "tests/test_demo.py::test_demo"
"""


def build_repo(tmp_path: Path, *, spec: str = SPEC, trace: str = TRACE) -> Path:
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(spec)
    (tmp_path / "specs" / "demo" / "trace.yaml").write_text(trace)
    return tmp_path


def fake_collect(node_ids):
    return lambda repo_root: set(node_ids)


def test_valid_repo_passes(tmp_path):
    root = build_repo(tmp_path)
    (root / "tests").mkdir()
    (root / "tests" / "test_demo.py").write_text("def test_demo():\n    pass\n")
    report = check_feature(root, "demo", collect_pytest=fake_collect(
        {"tests/test_demo.py::test_demo"}))
    assert report.ok, report.problems


def test_nonexistent_pytest_test_fails_loudly(tmp_path):
    root = build_repo(tmp_path)
    report = check_feature(root, "demo", collect_pytest=fake_collect(
        {"tests/test_demo.py::test_other"}))
    assert not report.ok
    assert any("tests/test_demo.py::test_demo" in p for p in report.problems)


def test_mapped_id_missing_from_spec_fails(tmp_path):
    root = build_repo(tmp_path, trace="requirements:\n  FR-009:\n    verifies:\n"
                                   "      - kind: manual\n        selector: review\n")
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok
    assert any("FR-009" in p for p in report.problems)


def test_missing_trace_yaml_is_a_problem(tmp_path):
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(SPEC)
    report = check_feature(tmp_path, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok
    assert any("trace.yaml" in p for p in report.problems)


def test_missing_spec_is_a_problem(tmp_path):
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "trace.yaml").write_text(TRACE)
    report = check_feature(tmp_path, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok
    assert any("spec.md" in p for p in report.problems)


def test_xunit_selector_resolves_by_source_discovery(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: xunit\n        selector: \"FullyQualifiedName~SerializationTests\"\n",
    )
    (root / "ShopTests").mkdir()
    (root / "ShopTests" / "SerializationTests.cs").write_text(
        "namespace Shop.Tests;\n"
        "public class SerializationTests {\n"
        "    [Fact]\n"
        "    public void RoundTrip_PreservesFields() { }\n"
        "}\n"
    )
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert report.ok, report.problems


def test_xunit_custom_fact_attribute_resolves(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: xunit\n        selector: \"FullyQualifiedName~CatalogueTests.Round\"\n",
    )
    (root / "ShopTests").mkdir()
    (root / "ShopTests" / "CatalogueTests.cs").write_text(
        "namespace Shop.Tests;\n"
        "public class CatalogueTests {\n"
        "    [PlatformFact]\n"
        "    public void RoundTrip() { }\n"
        "}\n"
    )
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert report.ok, report.problems


def test_unknown_xunit_selector_fails(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: xunit\n        selector: \"FullyQualifiedName~Nope\"\n",
    )
    (root / "ShopTests").mkdir()
    (root / "ShopTests" / "SerializationTests.cs").write_text(
        "namespace Shop.Tests;\n"
        "public class SerializationTests {\n"
        "    [Fact]\n"
        "    public void RoundTrip_PreservesFields() { }\n"
        "}\n"
    )
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok


def test_xunit_nested_helper_class_does_not_capture_methods(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: xunit\n        selector: \"FullyQualifiedName~SerializationTests\"\n",
    )
    (root / "ShopTests").mkdir()
    (root / "ShopTests" / "SerializationTests.cs").write_text(
        "namespace Shop.Tests;\n"
        "public class SerializationTests {\n"
        "    private sealed class Fixture { }\n"
        "    [Fact]\n"
        "    public void RoundTrip_PreservesFields() { }\n"
        "}\n"
    )
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert report.ok, report.problems


def test_validator_selector_resolves_by_script_path(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: validator\n        selector: \"tools/check_schema.py --check\"\n",
    )
    (root / "tools").mkdir(parents=True, exist_ok=True)
    (root / "tools" / "check_schema.py").write_text("")
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert report.ok, report.problems


def test_unknown_validator_script_fails(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: validator\n        selector: \"tools/missing_schema.py --check\"\n",
    )
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok
    assert any("missing_schema.py" in p for p in report.problems)


JOURNEYS_YAML = """\
schema_version: 1
journeys:
  - id: checkout-close
    title: Close out a checkout
  - id: run-sheets-worksheet-coverage
    title: Cover the worksheet
"""


def test_journey_ref_resolves(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: uijourney\n"
              "        selector: \"journeys.yaml#journey=checkout-close\"\n",
    )
    (root / "journeys.yaml").write_text(JOURNEYS_YAML)
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert report.ok, report.problems


def test_journey_catalog_is_looked_up_from_repo_root_only(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: uijourney\n"
              "        selector: \"journeys.yaml#journey=checkout-close\"\n",
    )
    (root / "tools" / "journeys").mkdir(parents=True)
    (root / "tools" / "journeys" / "journeys.yaml").write_text(JOURNEYS_YAML)
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok
    assert any("journeys.yaml not found" in p for p in report.problems)


def test_unknown_journey_fails(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: uijourney\n"
              "        selector: \"journeys.yaml#journey=no-such-journey\"\n",
    )
    (root / "journeys.yaml").write_text(JOURNEYS_YAML)
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert not report.ok
    assert any("no-such-journey" in p for p in report.problems)


def test_manual_selector_never_blocks(tmp_path):
    root = build_repo(
        tmp_path,
        trace="requirements:\n  FR-001:\n    verifies:\n"
              "      - kind: manual\n        selector: \"product-owner sign-off\"\n",
    )
    report = check_feature(root, "demo", collect_pytest=fake_collect(set()))
    assert report.ok, report.problems


def test_default_collector_uses_real_pytest(tmp_path):
    """The injected collector is a test seam; the default shells out to pytest."""
    root = build_repo(tmp_path)
    (root / "tests").mkdir()
    (root / "tests" / "test_demo.py").write_text("def test_demo():\n    pass\n")
    report = check_feature(root, "demo")
    assert report.ok, report.problems
