"""CLI contract tests: exit codes, --commit, --artifacts-dir, terse errors."""

import pytest

from spec_evidence.cli import main
from spec_evidence.report import build_report

COMMIT = "cafe1234567890"

REPO_FILES = {
    "specs/demo/spec.md": (
        "# Feature Specification: demo\n\n"
        "## Requirements *(mandatory)*\n\n"
        "- **FR-001**: One MUST hold.\n"
    ),
    "specs/demo/trace.yaml": (
        "requirements:\n"
        "  FR-001:\n"
        "    verifies:\n"
        "      - kind: manual\n"
        "        selector: review\n"
    ),
    "artifacts/evidence/test-results/COMMIT": COMMIT,
}


@pytest.fixture
def repo(tmp_path):
    for name, content in REPO_FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return tmp_path


def test_check_pass_exits_zero(repo, capsys):
    assert main(["--repo-root", str(repo), "check", "demo"]) == 0
    assert "PASS" in capsys.readouterr().out


def test_check_problems_exit_one(tmp_path, capsys):
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(REPO_FILES["specs/demo/spec.md"])
    (tmp_path / "specs" / "demo" / "trace.yaml").write_text(
        "requirements:\n"
        "  FR-001:\n"
        "    verifies:\n"
        "      - kind: pytest\n"
        "        selector: \"tests/test_missing.py::test_nope\"\n"
    )
    assert main(["--repo-root", str(tmp_path), "check", "demo"]) == 1
    captured = capsys.readouterr()
    assert "test_nope" in captured.err
    assert "FAIL" in captured.out


def test_check_unknown_feature_exits_two(repo, capsys):
    assert main(["--repo-root", str(repo), "check", "nope"]) == 2
    assert "nope" in capsys.readouterr().err


def test_report_prints_states_and_exits_zero(repo, capsys):
    code = main(["--repo-root", str(repo), "report", "demo", "--commit", COMMIT])
    assert code == 0
    out = capsys.readouterr().out
    assert "FR-001" in out
    assert "linked" in out
    assert "summary:" in out


def test_report_with_suites_config(repo, monkeypatch):
    """Suite config: collection runs per suite recipe."""
    import spec_evidence.suites as suites_mod
    monkeypatch.setattr(
        suites_mod, "collect_all",
        lambda root, suites: {"tests/test_demo.py::test_demo"},
    )
    conf = repo / "spec-evidence.suites.yaml"
    conf.write_text("suites:\n  backend:\n    paths: [tests]\n")
    report = build_report(repo, "demo", "abc123", artifacts_dir=repo / "empty",
                          suites_config=conf)
    states = {o.requirement_id: o.state.value for o in report.outcomes}
    assert states["FR-001"] == "linked"


def test_report_artifacts_dir_override(repo, tmp_path, capsys):
    alt = tmp_path / "alt"
    alt.mkdir()
    (alt / "extra-results.yaml").write_text(
        "results:\n"
        "  - selector: review\n"
        "    status: blocked\n"
        "    reason: not performed\n"
    )
    code = main([
        "--repo-root", str(repo), "report", "demo",
        "--commit", COMMIT, "--artifacts-dir", str(alt),
    ])
    assert code == 0
    assert "blocked" in capsys.readouterr().out


def test_report_unresolvable_head_exits_two(repo, capsys):
    code = main(["--repo-root", str(repo), "report", "demo", "--commit", "HEAD"])
    assert code == 2
    assert "HEAD" in capsys.readouterr().err


def test_report_malformed_mapping_exits_two(tmp_path, capsys):
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(REPO_FILES["specs/demo/spec.md"])
    (tmp_path / "specs" / "demo" / "trace.yaml").write_text("requirements: []\n")
    code = main(["--repo-root", str(tmp_path), "report", "demo", "--commit", COMMIT])
    assert code == 2
    assert "requirements" in capsys.readouterr().err


def test_identities_pass_exits_zero(repo, capsys):
    code = main(["--repo-root", str(repo), "identities", "demo"])
    assert code == 0
    assert "1 keyed requirements" in capsys.readouterr().out


def test_identities_zero_requirements_exits_one(tmp_path, capsys):
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text("# no ids here\n")
    code = main(["--repo-root", str(tmp_path), "identities", "demo"])
    assert code == 1
    assert "no keyed requirements" in capsys.readouterr().err


def test_propose_writes_candidate(tmp_path):
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(
        "# Spec\n\n- **FR-001**: One MUST hold.\n"
    )
    (tmp_path / "specs" / "demo" / "plan.md").write_text(
        "- **FR-001**: verifie : `tests/test_demo.py::test_demo`\n"
    )
    out = tmp_path / "candidate.yaml"
    code = main(["--repo-root", str(tmp_path), "propose", "demo", "--write", str(out)])
    assert code == 0
    text = out.read_text()
    assert "FR-001" in text
    assert "tests/test_demo.py::test_demo" in text
    assert "spec-evidence propose" in text


def test_propose_refuses_to_overwrite_a_reviewed_mapping(tmp_path, capsys):
    """A hook may call propose, so it must never discard a reviewed mapping.

    The reviewed file is the human's work; regenerating it silently would turn
    every lifecycle run into a rollback of the review. Overwriting is opt-in.
    """
    (tmp_path / "specs" / "demo").mkdir(parents=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(
        "# Spec\n\n- **FR-001**: One MUST hold.\n"
    )
    (tmp_path / "specs" / "demo" / "plan.md").write_text(
        "- **FR-001**: verifie : `tests/test_demo.py::test_demo`\n"
    )
    reviewed = tmp_path / "specs" / "demo" / "trace.yaml"
    reviewed.write_text("# reviewed by a human\n")

    code = main(["--repo-root", str(tmp_path), "propose", "demo", "--write", str(reviewed)])

    assert code == 2
    assert "--force" in capsys.readouterr().err
    assert reviewed.read_text() == "# reviewed by a human\n"


def test_propose_force_overwrites(tmp_path):
    (tmp_path / "specs" / "demo").mkdir(parents=True, exist_ok=True)
    (tmp_path / "specs" / "demo" / "spec.md").write_text(
        "# Spec\n\n- **FR-001**: One MUST hold.\n"
    )
    (tmp_path / "specs" / "demo" / "plan.md").write_text(
        "- **FR-001**: verifie : `tests/test_demo.py::test_demo`\n"
    )
    reviewed = tmp_path / "specs" / "demo" / "trace.yaml"
    reviewed.write_text("# stale\n")

    code = main(
        ["--repo-root", str(tmp_path), "propose", "demo", "--write", str(reviewed), "--force"]
    )

    assert code == 0
    assert "tests/test_demo.py::test_demo" in reviewed.read_text()
