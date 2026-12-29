"""Contract tests for the extension's shell surface.

The scripts are the boundary between a lifecycle hook and the CLI. What matters
is that they fail loudly rather than silently succeeding, resolve the current
feature the way Spec Kit records it, and cannot write a mapping by accident.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def _run(
    script: str,
    *args: str,
    cwd: Path,
    env: dict[str, str] | None = None,
    scripts_dir: Path = SCRIPTS,
):
    base = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SPEC_EVIDENCE_", "GIT_"))
    }
    base["PATH"] = os.environ.get("PATH", "")
    if env:
        base.update(env)
    return subprocess.run(
        [str(scripts_dir / script), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=base,
        check=False,  # exit codes are the assertion, not an exception
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A minimal git repo with one feature. Tests that need no CLI set PATH themselves."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    specs = tmp_path / "specs" / "001-demo"
    specs.mkdir(parents=True)
    (specs / "spec.md").write_text(
        "# Feature Specification: demo\n\n- **FR-001**: One MUST hold.\n",
        encoding="utf-8",
    )
    (tmp_path / ".specify").mkdir()
    (tmp_path / ".specify" / "feature.json").write_text(
        '{\n  "feature_directory": "specs/001-demo"\n}\n', encoding="utf-8"
    )
    return tmp_path


def test_missing_cli_fails_loudly_naming_the_tool(repo: Path, tmp_path: Path):
    """A missing dependency is reported, never a silent success."""
    ext_scripts = tmp_path / "ext" / "scripts"
    ext_scripts.mkdir(parents=True)
    for src in SCRIPTS.iterdir():
        if src.is_file():
            dst = ext_scripts / src.name
            shutil.copy2(src, dst)
            dst.chmod(0o755)
    result = _run(
        "identities.sh",
        "001-demo",
        cwd=repo,
        env={"PATH": "/nonexistent"},
        scripts_dir=ext_scripts,
    )
    assert result.returncode == 1
    assert "spec-evidence is not installed" in result.stderr


def test_evidence_lib_handles_bare_argv0_and_unset_dev_checkout(tmp_path: Path):
    """Sourcing evidence-lib.sh with bare $0 and empty/unset DEV_CHECKOUT fails cleanly."""
    lib = tmp_path / "ext" / "scripts" / "evidence-lib.sh"
    lib.parent.mkdir(parents=True)
    shutil.copy2(SCRIPTS / "evidence-lib.sh", lib)
    result = subprocess.run(
        ["/bin/sh", "-c", 'set -eu; . "$1"; evidence_resolve_cli', "identities.sh", str(lib)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={"PATH": "/nonexistent"},
        check=False,
    )
    assert result.returncode == 1
    assert "spec-evidence is not installed" in result.stderr


def test_evidence_cli_must_be_executable(repo: Path):
    result = _run(
        "identities.sh",
        "001-demo",
        cwd=repo,
        env={"SPEC_EVIDENCE_CLI": str(repo / "nope"), "PATH": "/nonexistent"},
    )
    assert result.returncode == 1
    assert "nothing executable exists there" in result.stderr


def test_current_feature_falls_back_to_feature_json(repo: Path):
    """With no argument, the feature comes from .specify/feature.json."""
    fake = repo / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'args:%s\\n\' "$*"\n', encoding="utf-8")
    fake.chmod(0o755)

    result = _run("identities.sh", cwd=repo, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 0
    assert "001-demo" in result.stdout, result.stdout


def test_missing_feature_json_fails_rather_than_guessing(tmp_path: Path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    fake = tmp_path / "fake-cli"
    fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake.chmod(0o755)

    result = _run("identities.sh", cwd=tmp_path, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 1
    assert "does not exist to name the current one" in result.stderr


def test_propose_without_write_touches_nothing(repo: Path):
    """The hook calls propose with no --write: it must print, not write."""
    fake = repo / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'candidate\\n\'\n', encoding="utf-8")
    fake.chmod(0o755)
    before = sorted(p.name for p in (repo / "specs" / "001-demo").iterdir())

    result = _run("propose.sh", "001-demo", cwd=repo, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 0
    assert "candidate" in result.stdout
    assert not (repo / "specs" / "001-demo" / "trace.yaml").exists()
    assert sorted(p.name for p in (repo / "specs" / "001-demo").iterdir()) == before


def test_propose_forwards_write_and_force(repo: Path):
    fake = repo / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'args:%s\\n\' "$*"\n', encoding="utf-8")
    fake.chmod(0o755)
    out = repo / "specs" / "001-demo" / "trace.yaml"

    result = _run(
        "propose.sh",
        "--write",
        str(out),
        "--force",
        "001-demo",
        cwd=repo,
        env={"SPEC_EVIDENCE_CLI": str(fake)},
    )

    assert result.returncode == 0
    assert "--write" in result.stdout and "--force" in result.stdout, result.stdout


def test_propose_rejects_more_than_one_feature(repo: Path):
    fake = repo / "fake-cli"
    fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake.chmod(0o755)

    result = _run("propose.sh", "001-demo", "002-other", cwd=repo, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 2
    assert "exactly one feature" in result.stderr


def test_suites_config_is_passed_through_when_present(repo: Path):
    (repo / "spec-evidence.suites.yaml").write_text("suites: {}\n", encoding="utf-8")
    fake = repo / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'args:%s\\n\' "$*"\n', encoding="utf-8")
    fake.chmod(0o755)

    result = _run("check.sh", "001-demo", cwd=repo, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 0
    assert "--suites" in result.stdout and "spec-evidence.suites.yaml" in result.stdout


def test_suites_flag_omitted_when_no_config(tmp_path: Path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    fake = tmp_path / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'args:%s\\n\' "$*"\n', encoding="utf-8")
    fake.chmod(0o755)

    result = _run("check.sh", "001-demo", cwd=tmp_path, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 0
    assert "--suites" not in result.stdout


def test_report_defaults_commit_to_head(repo: Path):
    fake = repo / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'args:%s\\n\' "$*"\n', encoding="utf-8")
    fake.chmod(0o755)

    result = _run("report.sh", "001-demo", cwd=repo, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 0
    assert "--commit HEAD" in result.stdout


def test_report_honours_evidence_commit(repo: Path):
    fake = repo / "fake-cli"
    fake.write_text('#!/bin/sh\nprintf \'args:%s\\n\' "$*"\n', encoding="utf-8")
    fake.chmod(0o755)

    result = _run(
        "report.sh",
        "001-demo",
        cwd=repo,
        env={"SPEC_EVIDENCE_CLI": str(fake), "SPEC_EVIDENCE_COMMIT": "cafe1234567890"},
    )

    assert result.returncode == 0
    assert "--commit cafe1234567890" in result.stdout


def test_cli_exit_code_is_propagated_verbatim(repo: Path):
    """1 means 'findings exist', 2 means 'you invoked me wrong'. Not collapsed."""
    fake = repo / "fake-cli"
    fake.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    fake.chmod(0o755)

    result = _run("identities.sh", "001-demo", cwd=repo, env={"SPEC_EVIDENCE_CLI": str(fake)})

    assert result.returncode == 1
