"""Test-suite recipes: how to list each suite's pytest tests in a repo.

Repos often run several suites with different working directories,
interpreters, and ``PYTHONPATH`` setups. A recipe file, passed with ``--suites``, tells
``check``/``report``/``propose`` how to collect each one::

    suites:
      backend:
        cwd: services/api
        python: .venv/bin/python
        env: {PYTHONPATH: .}
        paths: [tests]

Selectors stay in the coordinates their suite collects (a backend test is
``tests/test_x.py::test_y``, matching how CI writes the JUnit XML).
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Suite:
    name: str
    cwd: str  # relative to repo root; "" = repo root
    python: str  # interpreter path, relative to the suite cwd
    env: dict[str, str] = field(default_factory=dict)
    paths: tuple[str, ...] = (".",)


def load_suites(config_path: Path) -> list[Suite]:
    data = yaml.safe_load(Path(config_path).read_text(encoding="utf-8")) or {}
    raw = data.get("suites")
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"{config_path}: missing non-empty 'suites' mapping")
    suites: list[Suite] = []
    for name, entry in raw.items():
        if not isinstance(entry, dict):
            raise TypeError(f"{config_path}: suite {name!r} must be a mapping")
        suites.append(
            Suite(
                name=str(name),
                cwd=str(entry.get("cwd", "")),
                python=str(entry.get("python", "")),
                env={str(k): str(v) for k, v in (entry.get("env") or {}).items()},
                paths=tuple(str(p) for p in entry.get("paths", ["."])),
            )
        )
    return suites


def default_suites() -> list[Suite]:
    """Single root-level collection with the running interpreter (old behavior)."""
    return [Suite(name="default", cwd="", python=sys.executable, paths=(".",))]


def resolve_python(repo_root: Path, suite: Suite) -> str:
    # Absolute but NOT symlink-resolved: resolving .venv/bin/python to the
    # system interpreter would break venv site-packages detection.
    candidate = Path(os.path.normpath(repo_root / suite.cwd / suite.python))
    if not candidate.is_file():
        raise FileNotFoundError(
            f"suite {suite.name!r}: interpreter not found: {candidate}"
        )
    return str(candidate)


def collect_all(repo_root: Path, suites: list[Suite]) -> set[str]:
    """Collect pytest node ids from every suite; returns the union."""
    repo_root = Path(repo_root)
    ids: set[str] = set()
    for suite in suites:
        cmd = [
            resolve_python(repo_root, suite),
            "-m", "pytest", "--collect-only", "-q", *suite.paths,
        ]
        env = dict(os.environ)
        env.update(suite.env)
        result = subprocess.run(
            cmd,
            cwd=repo_root / suite.cwd if suite.cwd else repo_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if result.returncode not in (0, 5):  # 5 = no tests collected
            raise RuntimeError(
                f"suite {suite.name!r}: pytest --collect-only failed "
                f"(exit {result.returncode}): {result.stderr[-400:]}"
            )
        ids.update(line.strip() for line in result.stdout.splitlines() if "::" in line)
    return ids
