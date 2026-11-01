"""Identity-check contract tests: IDs present, references resolvable."""

from pathlib import Path

from spec_evidence.identities import check_identities


def make_repo(tmp_path: Path, specs: dict[str, str]) -> Path:
    for feature, text in specs.items():
        d = tmp_path / "specs" / feature
        d.mkdir(parents=True)
        (d / "spec.md").write_text(text)
    return tmp_path

GOOD = (
    "# Spec\n\n## Requirements\n\n- **FR-001**: X MUST hold.\n\n"
    "See FR-001 above and the SC-001 criterion below.\n\n"
    "- **SC-001**: Y MUST hold.\n"
)

def test_zero_requirements_is_a_problem(tmp_path):
    root = make_repo(tmp_path, {"113-new": "# Spec\n\n## Behaviour\n\n- Does things.\n"})
    reports = check_identities(root, ["113-new"])
    assert reports[0].problems and "no keyed requirements" in reports[0].problems[0]

def test_defined_ids_and_self_references_pass(tmp_path):
    root = make_repo(tmp_path, {"110-x": GOOD})
    reports = check_identities(root, ["110-x"])
    assert reports[0].problems == []
    assert reports[0].warnings == []
    assert reports[0].requirement_count == 2

def test_cross_spec_reference_warns_but_passes(tmp_path):
    root = make_repo(tmp_path, {
        "110-x": GOOD,
        "111-y": "# Spec\n\n- **FR-001**: relies on FR-001 of 110-x and SC-001 there.\n",
    })
    reports = {r.feature: r for r in check_identities(root, ["111-y"])}
    assert reports["111-y"].problems == []
    assert any("SC-001" in w and "110-x" in w for w in reports["111-y"].warnings)

def test_dangling_reference_fails(tmp_path):
    root = make_repo(tmp_path, {
        "110-x": "# Spec\n\n- **SC-005**: stays within the existing SC-009 budget.\n",
    })
    reports = check_identities(root, ["110-x"])
    assert any("SC-009" in p and "not defined" in p for p in reports[0].problems)

def test_id_like_constants_are_not_references(tmp_path):
    root = make_repo(tmp_path, {
        "111-y": "# Spec\n\n- **FR-001**: budget name SC001_MAX_LATENCY_S is a constant.\n",
    })
    reports = check_identities(root, ["111-y"])
    assert reports[0].problems == []
    assert reports[0].warnings == []

def test_missing_spec_is_a_problem(tmp_path):
    root = make_repo(tmp_path, {"110-x": GOOD})
    (root / "specs" / "110-x" / "spec.md").unlink()
    reports = check_identities(root, ["110-x"])
    assert any("spec.md" in p for p in reports[0].problems)

def test_multiple_features_checked_together(tmp_path):
    root = make_repo(tmp_path, {"110-x": GOOD, "113-new": "# no ids\n"})
    reports = {r.feature: r for r in check_identities(root, ["110-x", "113-new"])}
    assert reports["110-x"].problems == []
    assert reports["113-new"].problems
