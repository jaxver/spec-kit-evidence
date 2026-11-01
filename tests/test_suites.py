"""Suite-config contract tests: multi-suite pytest collection for check."""

import sys
from pathlib import Path

from spec_evidence.suites import Suite, collect_all, default_suites, load_suites

CONFIG = f"""\
suites:
  backend:
    cwd: backend
    python: {sys.executable}
    env:
      PYTHONPATH: .
    paths: [tests]
  tools:
    python: {sys.executable}
    paths: [tools/tests]
"""


def write_config(tmp_path: Path, content: str = CONFIG) -> Path:
    path = tmp_path / "spec-evidence.suites.yaml"
    path.write_text(content)
    return path


def test_load_suites_preserves_order_and_fields(tmp_path):
    suites = load_suites(write_config(tmp_path))
    assert [s.name for s in suites] == ["backend", "tools"]
    assert suites[0].cwd == "backend"
    assert suites[0].python == sys.executable
    assert suites[0].env == {"PYTHONPATH": "."}
    assert suites[0].paths == ("tests",)
    assert suites[1].cwd == ""
    assert suites[1].env == {}


def test_missing_config_raises(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        load_suites(tmp_path / "nope.yaml")


def test_default_suites_is_single_root_suite():
    suites = default_suites()
    assert len(suites) == 1
    assert suites[0].cwd == ""
    assert suites[0].paths == (".",)


def test_collect_all_runs_each_suite(tmp_path):
    root = tmp_path
    (root / "backend" / "tests").mkdir(parents=True)
    (root / "backend" / "tests" / "test_a.py").write_text("def test_a():\n    pass\n")
    (root / "tools" / "tests").mkdir(parents=True)
    (root / "tools" / "tests" / "test_b.py").write_text("def test_b():\n    pass\n")
    suites = load_suites(write_config(tmp_path))
    ids = collect_all(root, suites)
    assert "tests/test_a.py::test_a" in ids  # ids are suite-cwd-relative
    assert "tools/tests/test_b.py::test_b" in ids


def test_collect_all_missing_interpreter_fails_loudly(tmp_path):
    suites = [Suite(name="ghost", cwd="", python="no/such/python", env={}, paths=(".",))]
    try:
        collect_all(tmp_path, suites)
    except FileNotFoundError as exc:
        assert "ghost" in str(exc)
    else:
        raise AssertionError("expected FileNotFoundError")
