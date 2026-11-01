"""Merge trace mappings with CI result artifacts into the evidence-state report.

Contract (DESIGN.md, CI result artifacts): consume pytest JUnit XML, .NET TRX, and
UI journey results attached to a commit SHA. Evidence from an earlier SHA is
``STALE``, never ``PASSED``.

Artifact conventions (v0):

- JUnit XML (``*.xml``) for pytest results; a testcase's outcome comes from
  ``<failure>``/``<error>``/``<skipped>`` children; identity from the ``file``
  attribute plus the bare (unparametrized) test name.
- TRX (``*.trx``) for xUnit results; ``testName`` carries the fully-qualified
  name; ``outcome`` is Passed/Failed/NotExecuted.
- ``extra-results.yaml`` for validator, journey, and manual results::

      results:
        - selector: "tools/check_schema.py --check"
          status: passed            # passed | failed | skipped | blocked
          commit: <sha>             # optional; falls back to the dir binding
          reason: "..."             # optional, surfaced on blocked

- Commit binding, most specific wins: JUnit ``<property name="commit">``
  (testcase, then testsuite), ``<artifact>.sha`` sidecar file, a single ``COMMIT``
  file in the artifacts dir. An artifact with no recorded SHA cannot prove
  anything at any commit (``BLOCKED``).
"""

from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from spec_evidence.check import (
    CollectPytest,
    resolve_verifications,
    xunit_selector_matches,
)
from spec_evidence.mapping import RequirementMapping, load_mapping
from spec_evidence.parser import feature_dir, parse_requirements
from spec_evidence.states import EvidenceState

DEFAULT_ARTIFACTS_DIR = Path("artifacts") / "evidence" / "test-results"


@dataclass
class RequirementOutcome:
    requirement_id: str
    state: EvidenceState
    detail: str  # which evidence produced the state, or why it is missing


@dataclass
class TraceReport:
    feature: str
    commit: str
    outcomes: list[RequirementOutcome] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for outcome in self.outcomes:
            counts[outcome.state.value] = counts.get(outcome.state.value, 0) + 1
        return counts


@dataclass(frozen=True)
class ArtifactEntry:
    """One recorded result, normalized across artifact formats."""

    kind: str  # pytest | xunit | validator | uijourney | manual
    selector: str  # match key (see module docstring)
    status: str  # passed | failed | blocked
    commit: str | None
    source: str  # artifact file the entry came from
    reason: str = ""


def build_report(
    repo_root: Path,
    feature: str,
    commit: str = "HEAD",
    *,
    artifacts_dir: Path | None = None,
    collect_pytest: CollectPytest | None = None,
    suites_config: Path | None = None,
):
    """Compute per-requirement evidence states for one feature at one commit.

    Resolution order per DESIGN.md: mapping entry, identity resolution,
    artifact lookup at the requested commit, STALE downgrade.
    """
    repo_root = Path(repo_root)
    if commit == "HEAD":
        commit = _resolve_head(repo_root)

    spec_dir = feature_dir(repo_root, feature)
    requirements = parse_requirements(spec_dir / "spec.md")
    mappings = {m.requirement_id: m for m in load_mapping(spec_dir / "trace.yaml")}
    resolution = resolve_verifications(
        repo_root, list(mappings.values()), collect_pytest, suites_config
    )

    artifacts_dir = artifacts_dir if artifacts_dir is not None else repo_root / DEFAULT_ARTIFACTS_DIR
    entries = load_artifacts(Path(artifacts_dir))

    outcomes = []
    for requirement in requirements:
        mapping = mappings.get(requirement.requirement_id)
        if mapping is None:
            outcomes.append(RequirementOutcome(
                requirement_id=requirement.requirement_id,
                state=EvidenceState.UNMAPPED,
                detail="no verification identified in trace.yaml",
            ))
            continue
        state, detail = _resolve_requirement(mapping, entries, commit, resolution)
        outcomes.append(RequirementOutcome(
            requirement_id=requirement.requirement_id, state=state, detail=detail,
        ))

    return TraceReport(feature=feature, commit=commit, outcomes=outcomes)


def _resolve_head(repo_root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo_root,
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise ValueError(f"cannot resolve HEAD in {repo_root}: {result.stderr.strip()}")
    return result.stdout.strip()




def _resolve_requirement(
    mapping: RequirementMapping,
    entries: list[ArtifactEntry],
    commit: str,
    resolution: dict[str, list[str]],
) -> tuple[EvidenceState, str]:
    states: list[EvidenceState] = []
    notes: list[str] = []
    for verification in mapping.verifies:
        if verification.kind == "manual":
            state, note = _manual_state(verification.selector, entries)
        else:
            state, note = _executable_state(verification, entries, commit)
            if state in (EvidenceState.BLOCKED, None) and verification.selector in resolution:
                # No direct artifact evidence: the static identity problem is
                # the more specific blocker (e.g. reference to a nonexistent
                # test). A recorded PASSED/FAILED/STALE artifact is not
                # overridden by source-discovery misses.
                state = EvidenceState.BLOCKED
                note = "; ".join(resolution[verification.selector])
        if state is not None:
            states.append(state)
        if note:
            notes.append(note)

    if not states:
        return EvidenceState.LINKED, "; ".join(notes) or "manual verification only"
    for state in (EvidenceState.FAILED, EvidenceState.BLOCKED, EvidenceState.STALE):
        if state in states:
            return state, "; ".join(notes)
    return EvidenceState.PASSED, "; ".join(notes)


def _manual_state(
    selector: str, entries: list[ArtifactEntry]
) -> tuple[EvidenceState | None, str]:
    """Manual entries never reach PASSED from artifacts: no record → LINKED."""
    matches = [e for e in entries if e.selector == selector]
    blocked = [e for e in matches if e.status == "blocked"]
    if blocked:
        reason = blocked[0].reason or "manual verification not performed"
        return EvidenceState.BLOCKED, f"manual {selector!r}: {reason}"
    if matches:
        return None, f"manual {selector!r}: recorded {matches[0].status}"
    return None, f"manual {selector!r}"


def _executable_state(
    verification, entries: list[ArtifactEntry], commit: str
) -> tuple[EvidenceState | None, str]:
    matches = _matching_entries(verification.kind, verification.selector, entries)
    if not matches:
        return EvidenceState.BLOCKED, f"no artifact for {verification.selector!r}"

    at_commit = [e for e in matches if _same_commit(e.commit, commit)]
    unbound = [e for e in matches if e.commit is None]
    if at_commit:
        failed = [e for e in at_commit if e.status == "failed"]
        if failed:
            return EvidenceState.FAILED, _describe(failed)
        blocked = [e for e in at_commit if e.status == "blocked"]
        if blocked:
            return EvidenceState.BLOCKED, _describe(blocked, blocked[0].reason)
        return EvidenceState.PASSED, _describe(at_commit)
    if unbound:
        return EvidenceState.BLOCKED, (
            f"artifact for {verification.selector!r} has no recorded commit SHA"
        )
    recorded = ", ".join(sorted({e.commit or "?" for e in matches}))
    return EvidenceState.STALE, (
        f"evidence for {verification.selector!r} is from {recorded}, not {commit[:9]}"
    )


def _matching_entries(
    kind: str, selector: str, entries: list[ArtifactEntry]
) -> list[ArtifactEntry]:
    if kind == "pytest":
        keys = _selector_keys(selector)
        return [e for e in entries if e.kind == "pytest" and e.selector in keys]
    if kind == "xunit":
        return [
            e for e in entries
            if e.kind == "xunit" and xunit_selector_matches(selector, e.selector)
        ]
    # validator / uijourney / manual: extra-results rows are selector-keyed;
    # the mapping's kind decides how the row is interpreted.
    return [e for e in entries if e.selector == selector]


def _selector_keys(selector: str) -> set[str]:
    """Key space a JUnit testcase may be filed under for this pytest node id."""
    file_part, _, name = selector.rpartition("::")
    name = name.split("[", 1)[0]
    keys = {f"{file_part}::{name}"}
    if file_part.endswith(".py"):
        module = file_part[:-3].replace("/", ".")
        keys.add(f"{module}::{name}")
    return keys


def _same_commit(left: str | None, right: str) -> bool:
    if not left or not right:
        return False
    return left.startswith(right) or right.startswith(left)


def _describe(matches: list[ArtifactEntry], reason: str = "") -> str:
    parts = [f"{m.selector} [{m.status}] ({m.source})" for m in matches[:3]]
    if len(matches) > 3:
        parts.append(f"… and {len(matches) - 3} more")
    text = "; ".join(parts)
    return f"{text}: {reason}" if reason else text


# --- artifact loading ---


def load_artifacts(artifacts_dir: Path) -> list[ArtifactEntry]:
    if not artifacts_dir.is_dir():
        return []
    dir_commit = _read_commit_file(artifacts_dir / "COMMIT")
    entries: list[ArtifactEntry] = []
    for xml_file in sorted(artifacts_dir.glob("*.xml")):
        entries.extend(_parse_junit(xml_file, _sidecar_commit(xml_file, dir_commit)))
    for trx_file in sorted(artifacts_dir.glob("*.trx")):
        entries.extend(_parse_trx(trx_file, _sidecar_commit(trx_file, dir_commit)))
    extra = artifacts_dir / "extra-results.yaml"
    if extra.is_file():
        entries.extend(_parse_extra(extra, dir_commit))
    return entries


def _read_commit_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").strip() or None


def _sidecar_commit(artifact: Path, dir_commit: str | None) -> str | None:
    return _read_commit_file(artifact.with_name(artifact.name + ".sha")) or dir_commit


def _properties_commit(element: ET.Element) -> str | None:
    properties = element.find("properties")
    if properties is None:
        return None
    for prop in properties.findall("property"):
        if prop.get("name", "").lower() in {"commit", "sha", "git_sha"}:
            value = (prop.get("value") or "").strip()
            if value:
                return value
    return None


def _parse_junit(path: Path, fallback_commit: str | None) -> list[ArtifactEntry]:
    root = ET.parse(path).getroot()
    entries: list[ArtifactEntry] = []
    for suite in root.iter("testsuite"):
        suite_commit = _properties_commit(suite) or fallback_commit
        for testcase in suite.iter("testcase"):
            if testcase.get("name") is None:
                continue  # aggregated suite entry, not a test
            commit = _properties_commit(testcase) or suite_commit
            if testcase.find("failure") is not None or testcase.find("error") is not None:
                status = "failed"
            elif testcase.find("skipped") is not None:
                status = "blocked"
            else:
                status = "passed"
            entries.append(
                ArtifactEntry(
                    kind="pytest",
                    selector=_junit_key(testcase),
                    status=status,
                    commit=commit,
                    source=path.name,
                )
            )
    return entries


def _junit_key(testcase: ET.Element) -> str:
    file_attr = testcase.get("file") or ""
    name = (testcase.get("name") or "").split("[", 1)[0]
    if file_attr:
        return f"{file_attr}::{name}"
    return f"{testcase.get('classname', '')}::{name}"


def _parse_trx(path: Path, fallback_commit: str | None) -> list[ArtifactEntry]:
    root = ET.parse(path).getroot()
    entries: list[ArtifactEntry] = []
    for result in root.iter("UnitTestResult"):
        outcome = result.get("outcome", "")
        status = {"Passed": "passed", "Failed": "failed"}.get(outcome, "blocked")
        entries.append(
            ArtifactEntry(
                kind="xunit",
                selector=result.get("testName", ""),
                status=status,
                commit=fallback_commit,
                source=path.name,
            )
        )
    return entries


def _parse_extra(path: Path, fallback_commit: str | None) -> list[ArtifactEntry]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries: list[ArtifactEntry] = []
    for i, item in enumerate(data.get("results", [])):
        selector = item.get("selector")
        raw_status = item.get("status")
        if not selector or not raw_status:
            raise ValueError(f"{path}: results[{i}] needs 'selector' and 'status'")
        status = "passed" if raw_status == "passed" else (
            "failed" if raw_status == "failed" else "blocked"
        )
        entries.append(
            ArtifactEntry(
                kind=item.get("kind", "manual"),
                selector=str(selector),
                status=status,
                commit=item.get("commit") or fallback_commit,
                source=path.name,
                reason=str(item.get("reason", "")),
            )
        )
    return entries


