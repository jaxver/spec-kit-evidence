"""Static trace validation: IDs well-formed, mappings resolvable, tests exist.

Suitable for a pre-push hook, scoped to changed features.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from spec_evidence.mapping import load_mapping
from spec_evidence.parser import feature_dir, parse_requirements


@dataclass
class CheckReport:
    feature: str
    ok: bool
    problems: list[str] = field(default_factory=list)


CollectPytest = Callable[[Path], set[str]]


def check_feature(
    repo_root: Path,
    feature: str,
    *,
    collect_pytest: CollectPytest | None = None,
    suites_config: Path | None = None,
) -> CheckReport:
    """Validate one feature's spec IDs and trace mappings.

    Verifies (1) spec parses, (2) every mapped requirement ID exists in the
    spec, (3) every selector resolves to a real test/command in the repository:
    pytest node ids against ``pytest --collect-only`` output (``collect_pytest``
    overrides the runner in tests), xUnit selectors against committed C#
    ``[Fact]``/``[Theory]`` sources, validator commands against existing
    scripts, journey refs against the journey catalog.
    """
    repo_root = Path(repo_root)
    problems: list[str] = []

    spec_dir = feature_dir(repo_root, feature)

    try:
        requirements = parse_requirements(spec_dir / "spec.md")
    except FileNotFoundError:
        problems.append(f"{spec_dir / 'spec.md'}: spec file missing")
        requirements = []

    try:
        mappings = load_mapping(spec_dir / "trace.yaml")
    except FileNotFoundError:
        problems.append(f"{spec_dir / 'trace.yaml'}: mapping file missing")
        mappings = []

    spec_ids = {r.requirement_id for r in requirements}
    resolution = resolve_verifications(
        repo_root, mappings, collect_pytest, suites_config
    )
    for mapping in mappings:
        if mapping.requirement_id not in spec_ids:
            problems.append(
                f"{mapping.requirement_id}: mapped requirement not defined in spec.md"
            )
        for verification in mapping.verifies:
            problems.extend(resolution.get(verification.selector, []))

    return CheckReport(feature, not problems, problems)


def resolve_verifications(
    repo_root: Path,
    mappings,
    collect_pytest: CollectPytest | None = None,
    suites_config: Path | None = None,
) -> dict[str, list[str]]:
    """Resolve every mapped selector against the repository.

    Returns ``{selector: [problems]}`` for the selectors that do not resolve;
    shared by ``check`` and ``report``.
    """
    repo_root = Path(repo_root)
    problems: dict[str, list[str]] = {}
    collected: set[str] | None = None
    for mapping in mappings:
        for verification in mapping.verifies:
            if verification.kind == "pytest":
                if collected is None:
                    if collect_pytest is not None:
                        collected = collect_pytest(repo_root)
                    elif suites_config is not None:
                        from spec_evidence.suites import collect_all, load_suites

                        collected = collect_all(
                            repo_root, load_suites(Path(suites_config))
                        )
                    else:
                        collected = _collect(repo_root)
                found = _resolve_pytest(verification.selector, collected)
            elif verification.kind == "xunit":
                found = _resolve_xunit(repo_root, verification.selector)
            elif verification.kind == "validator":
                found = _resolve_validator(repo_root, verification.selector)
            elif verification.kind == "uijourney":
                found = _resolve_journey(repo_root, verification.selector)
            else:
                found = []  # manual: a human reference; nothing to resolve
            if found:
                problems[verification.selector] = found
    return problems


def _collect(repo_root: Path) -> set[str]:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "."],
        cwd=repo_root,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    return {line for line in result.stdout.splitlines() if "::" in line}


def xunit_selector_matches(selector: str, fqn: str) -> bool:
    """True when an xUnit name filter term matches a fully-qualified name.

    Supports ``FullyQualifiedName~substring``, ``FullyQualifiedName=exact``,
    and ``|``-separated alternatives (OR), as in ``dotnet test --filter``.
    """
    for term in selector.split("|"):
        term = term.strip()
        if "~" in term:
            field, _, value = term.partition("~")
            if field.strip() == "FullyQualifiedName" and value in fqn:
                return True
        elif "=" in term:
            field, _, value = term.partition("=")
            if field.strip() == "FullyQualifiedName" and value == fqn:
                return True
    return False


def _resolve_pytest(selector: str, collected: set[str]) -> list[str]:
    if selector not in collected:
        return [f"pytest selector {selector!r}: no such collected test"]
    return []


def _resolve_xunit(repo_root: Path, selector: str) -> list[str]:
    """Match an xUnit name filter (``FullyQualifiedName~part`` or ``=exact``,
    ``|``-separated alternatives) against committed test sources."""
    fqns = _discover_xunit_tests(repo_root)
    for term in selector.split("|"):
        term = term.strip()
        if "~" in term:
            field, _, value = term.partition("~")
            if field.strip() != "FullyQualifiedName":
                continue
            if any(value in fqn for fqn in fqns):
                return []
        elif "=" in term:
            field, _, value = term.partition("=")
            if field.strip() != "FullyQualifiedName":
                continue
            if value in fqns:
                return []
    return [f"xunit selector {selector!r}: no committed test matches"]


_SKIP_DIRS = {".git", "bin", "obj", "node_modules"}
# Any attribute named *Fact or *Theory (xunit subclasses such as PlatformFact count).
_FACT_RE = re.compile(r"\[\w*(?:Fact|Theory)(?:\([^)]*\))?\]")
_CLASS_RE = re.compile(r"\b(?:class|struct)\s+(\w+)")
_METHOD_RE = re.compile(
    r"\bpublic\s+(?:async\s+)?(?:Task|void)\s+(\w+)\s*\("
)
_NAMESPACE_RE = re.compile(r"\bnamespace\s+([\w.]+)")


def _discover_xunit_tests(repo_root: Path) -> set[str]:
    fqns: set[str] = set()
    for cs_file in sorted(repo_root.rglob("*.cs")):
        if _SKIP_DIRS & set(cs_file.parts):
            continue
        namespace = ""
        current_class = ""
        last_class_indent = -1
        pending_fact = False
        for line in cs_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if match := _NAMESPACE_RE.search(line):
                namespace = match.group(1)
            if match := _CLASS_RE.search(line):
                # Only sibling-or-outer classes become the current test class;
                # a nested helper class must not capture later test methods.
                indent = len(line) - len(line.lstrip())
                if not current_class or indent <= last_class_indent:
                    current_class = match.group(1)
                    last_class_indent = indent
            if _FACT_RE.search(line):
                pending_fact = True
                continue
            if pending_fact and (match := _METHOD_RE.search(line)):
                fqns.add(f"{namespace}.{current_class}.{match.group(1)}")
                pending_fact = False
    return fqns


def _resolve_validator(repo_root: Path, selector: str) -> list[str]:
    script = selector.split()[0] if selector.split() else ""
    if "/" in script and not (repo_root / script).is_file():
        return [f"validator selector {selector!r}: {script} not found in repo"]
    return []


def _resolve_journey(repo_root: Path, selector: str) -> list[str]:
    file_part, sep, journey_part = selector.partition("#")
    if not sep or not journey_part.startswith("journey="):
        return [f"uijourney selector {selector!r}: expected '<file>#journey=<id>'"]
    journey_id = journey_part.removeprefix("journey=").strip()
    catalog = repo_root / file_part
    if not catalog.is_file():
        return [f"uijourney selector {selector!r}: {file_part} not found in repo"]
    data = yaml.safe_load(catalog.read_text(encoding="utf-8")) or {}
    journey_ids = {j.get("id") for j in data.get("journeys", [])}
    if journey_id not in journey_ids:
        return [f"uijourney selector {selector!r}: no journey {journey_id!r} in {file_part}"]
    return []
