"""Report contract tests: six evidence states from synthetic artifact fixtures."""

import subprocess
from pathlib import Path

from spec_evidence.report import build_report

COMMIT = "cafe1234567890"
OLDER = "beef9999999999"

SPEC = """\
# Feature Specification: demo

## Requirements *(mandatory)*

- **FR-001**: One MUST hold.
- **FR-002**: Two MUST hold.
- **FR-003**: Three MUST hold.
- **FR-004**: Four MUST hold.
- **FR-005**: Five MUST hold.
- **FR-006**: Six MUST hold.
- **FR-007**: Seven MUST hold.
"""

NODE_IDS = {
    "tests/test_demo.py::test_one",
    "tests/test_demo.py::test_three",
}


def build_repo(tmp_path: Path, artifacts: dict[str, str] | None = None) -> Path:
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(SPEC)
    (tmp_path / "specs" / "demo" / "trace.yaml").write_text(
        """\
requirements:
  FR-001:
    verifies:
      - kind: pytest
        selector: "tests/test_demo.py::test_one"
      - kind: manual
        selector: "product-owner sign-off"
  FR-002:
    verifies:
      - kind: xunit
        selector: "FullyQualifiedName~SerializationTests"
  FR-003:
    verifies:
      - kind: pytest
        selector: "tests/test_demo.py::test_three"
  FR-004:
    verifies:
      - kind: validator
        selector: "tools/check_schema.py --check"
  FR-005:
    verifies:
      - kind: manual
        selector: "product-owner sign-off"
  FR-007:
    verifies:
      - kind: manual
        selector: "windows runner walk-through"
"""
    )
    (tmp_path / "tools").mkdir(parents=True, exist_ok=True)
    (tmp_path / "tools" / "check_schema.py").write_text("")
    for name, content in (artifacts or {}).items():
        path = tmp_path / "artifacts" / "evidence" / "test-results" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return tmp_path


def collect(repo_root: Path) -> set[str]:
    return set(NODE_IDS)


def outcomes_of(root: Path):
    report = build_report(root, "demo", COMMIT, collect_pytest=collect)
    return {o.requirement_id: o for o in report.outcomes}


JUNIT_PASSED = (
    '<testsuites><testsuite name="pytest" failures="0" tests="1">'
    '<testcase classname="tests.test_demo" name="test_one" file="tests/test_demo.py" line="1"/>'
    "</testsuite></testsuites>"
)
JUNIT_FAILED = (
    '<testsuites><testsuite name="pytest" failures="1" tests="1">'
    '<testcase classname="tests.test_demo" name="test_one" file="tests/test_demo.py" line="1">'
    "<failure>assert False</failure></testcase></testsuite></testsuites>"
)
JUNIT_SKIPPED = (
    '<testsuites><testsuite name="pytest" skipped="1" tests="1">'
    '<testcase classname="tests.test_demo" name="test_one" file="tests/test_demo.py" line="1">'
    "<skipped/></testcase></testsuite></testsuites>"
)
TRX_FAILED = (
    '<TestRun><Results><UnitTestResult testName='
    '"Shop.Tests.SerializationTests.RoundTrip_PreservesFields" '
    'outcome="Failed"/></Results></TestRun>'
)
TRX_NOT_EXECUTED = (
    '<TestRun><Results><UnitTestResult testName='
    '"Shop.Tests.SerializationTests.RoundTrip_PreservesFields" '
    'outcome="NotExecuted"/></Results></TestRun>'
)


def test_passed_at_requested_commit(tmp_path):
    root = build_repo(tmp_path, {
        "backend.xml": JUNIT_PASSED,
        "COMMIT": COMMIT,
    })
    assert outcomes_of(root)["FR-001"].state.value == "passed"


def test_failed_at_requested_commit(tmp_path):
    root = build_repo(tmp_path, {
        "frontend.trx": TRX_FAILED,
        "COMMIT": COMMIT,
    })
    assert outcomes_of(root)["FR-002"].state.value == "failed"


def test_blocked_when_no_artifact(tmp_path):
    root = build_repo(tmp_path, {"COMMIT": COMMIT})
    outcome = outcomes_of(root)["FR-003"]
    assert outcome.state.value == "blocked"
    assert "test_three" in outcome.detail


def test_stale_when_earlier_sha(tmp_path):
    root = build_repo(tmp_path, {
        "extra-results.yaml": (
            "results:\n"
            "  - selector: \"tools/check_schema.py --check\"\n"
            "    status: passed\n"
            f"    commit: {OLDER}\n"
        ),
        "COMMIT": COMMIT,
    })
    outcome = outcomes_of(root)["FR-004"]
    assert outcome.state.value == "stale"
    assert OLDER[:8] in outcome.detail


def test_linked_for_manual_only(tmp_path):
    root = build_repo(tmp_path, {"COMMIT": COMMIT})
    assert outcomes_of(root)["FR-005"].state.value == "linked"


def test_unmapped_when_no_mapping_entry(tmp_path):
    root = build_repo(tmp_path, {"COMMIT": COMMIT})
    assert outcomes_of(root)["FR-006"].state.value == "unmapped"


def test_blocked_manual_with_reason(tmp_path):
    root = build_repo(tmp_path, {
        "extra-results.yaml": (
            "results:\n"
            "  - selector: \"windows runner walk-through\"\n"
            "    status: blocked\n"
            "    reason: \"needs a Windows runner\"\n"
        ),
        "COMMIT": COMMIT,
    })
    outcome = outcomes_of(root)["FR-007"]
    assert outcome.state.value == "blocked"
    assert "Windows runner" in outcome.detail


def test_manual_does_not_block_passed(tmp_path):
    root = build_repo(tmp_path, {"backend.xml": JUNIT_PASSED, "COMMIT": COMMIT})
    outcome = outcomes_of(root)["FR-001"]
    assert outcome.state.value == "passed"
    assert "sign-off" in outcome.detail


def test_failed_beats_blocked(tmp_path):
    root = build_repo(tmp_path, {
        "backend.xml": JUNIT_FAILED,  # FR-001 failed at requested commit
        "COMMIT": COMMIT,
    })
    assert outcomes_of(root)["FR-001"].state.value == "failed"


def test_junit_skipped_is_blocked(tmp_path):
    root = build_repo(tmp_path, {"backend.xml": JUNIT_SKIPPED, "COMMIT": COMMIT})
    assert outcomes_of(root)["FR-001"].state.value == "blocked"


def test_trx_not_executed_is_blocked(tmp_path):
    root = build_repo(tmp_path, {"frontend.trx": TRX_NOT_EXECUTED, "COMMIT": COMMIT})
    assert outcomes_of(root)["FR-002"].state.value == "blocked"


def test_unbound_artifact_is_blocked(tmp_path):
    """An artifact with no recorded SHA cannot prove anything."""
    root = build_repo(tmp_path, {"backend.xml": JUNIT_PASSED})
    outcome = outcomes_of(root)["FR-001"]
    assert outcome.state.value == "blocked"
    assert "SHA" in outcome.detail


def test_per_file_sha_sidecar_binds_artifact(tmp_path):
    root = build_repo(tmp_path, {
        "backend.xml": JUNIT_PASSED,
        "backend.xml.sha": COMMIT,
    })
    assert outcomes_of(root)["FR-001"].state.value == "passed"


def test_short_sha_matches_full_sha(tmp_path):
    """Artifacts and --commit may record SHAs at different lengths."""
    root = build_repo(tmp_path, {"backend.xml": JUNIT_PASSED, "COMMIT": COMMIT[:9]})
    assert outcomes_of(root)["FR-001"].state.value == "passed"


def test_all_six_states_appear(tmp_path):
    root = build_repo(tmp_path, {
        "backend.xml": JUNIT_PASSED,
        "frontend.trx": TRX_FAILED,
        "extra-results.yaml": (
            "results:\n"
            "  - selector: \"tools/check_schema.py --check\"\n"
            "    status: passed\n"
            f"    commit: {OLDER}\n"
        ),
        "COMMIT": COMMIT,
    })
    report = build_report(root, "demo", COMMIT, collect_pytest=collect)
    states = {o.requirement_id: o.state.value for o in report.outcomes}
    assert states == {
        "FR-001": "passed",
        "FR-002": "failed",
        "FR-003": "blocked",
        "FR-004": "stale",
        "FR-005": "linked",
        "FR-006": "unmapped",
        "FR-007": "linked",
    }
    assert report.summary() == {
        "passed": 1, "failed": 1, "blocked": 1, "stale": 1,
        "linked": 2, "unmapped": 1,
    }


def test_head_commit_resolves_through_git(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit",
         "--allow-empty", "-m", "x", "-q"],
        cwd=tmp_path, check=True,
    )
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    root = build_repo(tmp_path, {"backend.xml": JUNIT_PASSED, "COMMIT": sha})
    report = build_report(root, "demo", "HEAD", collect_pytest=collect)
    states = {o.requirement_id: o.state.value for o in report.outcomes}
    assert states["FR-001"] == "passed"


def test_artifacts_dir_override(tmp_path):
    root = build_repo(tmp_path)  # no artifacts under repo root
    alt = tmp_path / "ci-out"
    alt.mkdir()
    (alt / "backend.xml").write_text(JUNIT_PASSED)
    (alt / "COMMIT").write_text(COMMIT)
    report = build_report(root, "demo", COMMIT, collect_pytest=collect,
                          artifacts_dir=alt)
    states = {o.requirement_id: o.state.value for o in report.outcomes}
    assert states["FR-001"] == "passed"
