"""The README quickstart, run against the bundled examples/ feature."""

from __future__ import annotations

from pathlib import Path

from spec_evidence.cli import main

EXAMPLE_ROOT = Path(__file__).resolve().parents[1] / "examples"
FEATURE = "001-widget-api"
# The example's CI artifacts were recorded at this commit. Passing it explicitly
# keeps the output stable; `report` otherwise pins to the enclosing repo's HEAD.
COMMIT = "1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d"


def report_states(output: str) -> dict[str, str]:
    rows = {}
    for line in output.splitlines():
        if line.startswith("summary:"):
            continue
        requirement_id, state, _detail = line.split(maxsplit=2)
        rows[requirement_id] = state
    return rows


def test_check_passes(capsys):
    assert main(["--repo-root", str(EXAMPLE_ROOT), "check", FEATURE]) == 0
    assert f"{FEATURE}: PASS" in capsys.readouterr().out


def test_identities_pass(capsys):
    assert main(["--repo-root", str(EXAMPLE_ROOT), "identities", FEATURE]) == 0
    assert f"{FEATURE}: PASS (7 keyed requirements)" in capsys.readouterr().out


def test_report_states_and_summary(capsys):
    code = main(
        ["--repo-root", str(EXAMPLE_ROOT), "report", FEATURE, "--commit", COMMIT]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert report_states(out) == {
        "FR-001": "passed",
        "FR-002": "stale",
        "FR-003": "blocked",
        "FR-004": "linked",
        "FR-005": "unmapped",
        "SC-001": "unmapped",
        "US1/AC1": "passed",
    }
    assert out.splitlines()[-1] == (
        "summary: {'passed': 2, 'stale': 1, 'blocked': 1, 'linked': 1, 'unmapped': 2}"
    )


def test_propose_emits_a_reviewable_candidate(capsys):
    assert main(["--repo-root", str(EXAMPLE_ROOT), "propose", FEATURE]) == 0
    out = capsys.readouterr().out
    assert 'selector: "tests/test_widgets.py::test_create_widget"' in out
    assert out.endswith("unlinked:\n  - FR-004\n  - FR-005\n  - SC-001\n  - US1/AC1\n")
