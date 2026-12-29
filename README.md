# spec-kit-evidence

[![CI](https://github.com/jaxver/spec-kit-evidence/actions/workflows/ci.yml/badge.svg)](https://github.com/jaxver/spec-kit-evidence/actions/workflows/ci.yml)

Part of [agentic-dev-stack](https://github.com/jaxver/agentic-dev-stack).

**Version:** 0.1.0 · **Provides:** 4 commands, 3 hooks

A [Spec Kit](https://github.com/github/spec-kit) extension that reports requirement-to-evidence
traceability. For each requirement in `specs/<feature>/spec.md`, it reports which verification is
mapped to it and what the CI results say about the commit under review.

The Spec Kit commands (`/speckit.evidence.*`) are thin wrappers around a standalone CLI,
`spec-evidence`, which is installed from this repository. Both ship together.

**Status: experimental, v0.1.0.** Interfaces may change. Not published to PyPI or the Spec Kit catalog.

## Install

Requires Spec Kit `>=1.1.3` and Python 3.11+. Two parts, both from a checkout of this repository:

1. **The CLI, in the same Python environment as your project's tests.** `check` lists test IDs with `pytest --collect-only` using the interpreter that runs `spec-evidence`, so that environment must be able to import pytest and your project. Do not use an isolated tool install (`uv tool install`, `pipx`): it has neither, and every pytest selector then fails with `no such collected test`.

   ```bash
   cd /path/to/your/spec-kit-project
   . .venv/bin/activate                          # the environment your tests run in
   pip install pytest /path/to/spec-kit-evidence
   ```

2. **The Spec Kit extension.**

   ```bash
   specify extension add --dev /path/to/spec-kit-evidence
   ```

The package is not published to PyPI, so install it from the checkout as above.

The command wrappers look for the CLI in this order: `SPEC_EVIDENCE_CLI` (path to its entry point), `spec-evidence` on `PATH` (so activate the environment above before launching your agent), then `.venv/bin/spec-evidence` under `SPEC_EVIDENCE_DEV_CHECKOUT` or the extension's own directory. A missing CLI fails loudly and names what is missing; nothing is fetched. If the repository root contains `spec-evidence.suites.yaml`, the wrappers pass it as `--suites`.

## Spec Kit commands and hooks

| Command | What it does | Writes |
|---|---|---|
| `/speckit.evidence.identities` | Reports whether a spec carries keyed requirements and whether every ID it references is defined | no |
| `/speckit.evidence.check` | Validates `trace.yaml`: test selectors must resolve to a collected pytest test or an xUnit source | no |
| `/speckit.evidence.propose` | Generates a candidate `trace.yaml` from requirement IDs and test references colocated in the feature's own docs | only with `--write`, never over an existing file without `--force` |
| `/speckit.evidence.report` | Merges the mapping with CI result artifacts into per-requirement evidence states | no |

| Hook | Command | Optional |
|---|---|---|
| `after_tasks` | `identities` | no: a spec that reaches tasks with no keyed requirements has already broken the contract later stages rely on |
| `before_implement` | `check` | no: cheap early warning that a mapped selector does not resolve |
| `after_implement` | `propose` | **yes**: it is the one writing command, and a mandatory hook could regenerate a reviewed mapping |

## Why

Features accumulate requirements faster than anyone checks them. Convergence checks find
unfinished work and CI runs the tests, but nothing joins the two per requirement: which
requirements have an executable verification, and did it pass for the code under review?

## What it is not

- **Not a coverage tool.** It reports evidence states, not percentages.
- **Not a test runner.** It never runs test bodies. `check` lists test IDs with `pytest --collect-only`, which imports test modules. `report` reads results that CI already produced.
- **Not a judge of test quality.** A passing test is evidence that it passed, not that it asserts the requirement.
- **Not a mapping author.** `propose` drafts candidates from the feature's own docs. A person reviews them.

## Design contract

[DESIGN.md](DESIGN.md) records the full contract. These properties shape every command:

1. **Read the real artifacts.** Requirement IDs (`FR-###`, `SC-###`, and acceptance scenarios `US<n>/AC<m>`) come from `specs/<feature>/spec.md`. spec-evidence never edits spec files.
2. **Several verification kinds.** pytest, .NET xUnit, contract validators, UI journeys, and manual checks. A requirement may have several.
3. **Agent-proposed mappings are never trusted blindly.** `propose` output is a candidate until a person reviews it and `check` confirms every selector resolves.
4. **Consume CI results; pin them to commits.** A pass from yesterday is not proof for today's changes. Evidence from another commit is `STALE`, never `PASSED`.
5. **No coverage inference.** A test reference alone never produces `PASSED`. A requirement with no mapping is `UNMAPPED`. spec-evidence does not infer coverage from test names or text.

## Evidence states

| State | Meaning |
|---|---|
| `UNMAPPED` | `trace.yaml` names no verification for the requirement |
| `LINKED` | Only manual verifications are mapped. A human record is never an automated pass |
| `PASSED` | Every automated verification passed at the requested commit |
| `FAILED` | An automated verification failed at the requested commit |
| `BLOCKED` | Cannot be evaluated: no artifact for a selector, a skipped or not-run test, an artifact without a commit SHA, an unresolvable selector, or a manual record marked `blocked` |
| `STALE` | The only matching evidence is from another commit |

A requirement with several verifications takes the most severe state in the order `FAILED`, `BLOCKED`, `STALE`, `PASSED`. `LINKED` applies when every verification is manual.

A manual record marked `blocked` makes the requirement `BLOCKED`. Other manual records (`passed`, `failed`) appear in the report's detail text only. See [Known limits](#known-limits) for what that means for `failed`.

## Quickstart

`examples/` is a synthetic feature, `001-widget-api`, with a spec, a `trace.yaml`, and recorded CI results. To try it without a Spec Kit project, from this repository: `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`, activate the environment, then run from the repository root:

```bash
spec-evidence --repo-root examples check 001-widget-api
spec-evidence --repo-root examples identities 001-widget-api
spec-evidence --repo-root examples report 001-widget-api --commit 1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d
spec-evidence --repo-root examples propose 001-widget-api
```

`check` and `identities` print `PASS` and exit 0. `report` at the example commit prints:

```text
FR-001       passed   tests/test_widgets.py::test_create_widget [passed] (junit.xml)
FR-002       stale    evidence for 'tests/test_widgets.py::test_widget_names_are_unique' is from 9f8e7d6c5b4a3928170f1e2d3c4b5a69788796a5, not 1a2b3c4d5
FR-003       blocked  tests/test_widgets.py::test_export_widgets_as_csv [blocked] (junit.xml)
FR-004       linked   manual 'audit-review': recorded passed
FR-005       unmapped no verification identified in trace.yaml
SC-001       unmapped no verification identified in trace.yaml
US1/AC1      passed   tests/test_widgets.py::test_create_widget [passed] (junit.xml)
summary: {'passed': 2, 'stale': 1, 'blocked': 1, 'linked': 1, 'unmapped': 2}
```

`report` needs `--commit` because the example results are pinned to a sample commit, not to this checkout's `HEAD`. `propose` prints a candidate `trace.yaml` to stdout and writes nothing.

## Inputs

Under the repository root:

- `specs/<feature>/spec.md`: requirements as keyed bullets (`FR-001: ...`, `SC-001: ...`) and acceptance scenarios grouped under user stories. `tests/fixtures/spec-forms.md` shows the accepted forms.
- `specs/<feature>/trace.yaml`: the mapping from each requirement to its verifications. Each verification has a `kind` (`pytest`, `xunit`, `validator`, `uijourney`, or `manual`) and a `selector`.
- `artifacts/evidence/test-results/` (or `--artifacts-dir`): CI results. JUnit XML (`*.xml`), TRX (`*.trx`), and `extra-results.yaml` for validator, journey, and manual results.

Every artifact must say which commit it tested. The binding, most specific first:

1. JUnit `<property name="commit">` on a testcase, then on its testsuite.
2. `<artifact>.sha` beside the artifact, for example `junit.xml.sha`.
3. A single `COMMIT` file in the artifacts directory.

Each record in `extra-results.yaml` may carry its own `commit`; otherwise it takes the directory binding. An artifact with no recorded commit is `BLOCKED`.

## Commands

| Command | What it does |
|---|---|
| `spec-evidence check <feature>` | Validates requirement IDs and that mapped selectors resolve. Exits 1 on problems |
| `spec-evidence identities <feature>` | Checks that the spec carries keyed requirements and that every ID it references is defined |
| `spec-evidence report <feature> [--commit SHA]` | Merges `trace.yaml` with CI results into evidence states. Exits 0 once the states are computed |
| `spec-evidence propose <feature> [--write FILE] [--force]` | Prints a candidate `trace.yaml`. Writes a file only with `--write`, and never overwrites one without `--force` |

`--repo-root DIR` comes before the subcommand. `check`, `report`, and `propose` accept `--suites FILE`, a suite recipe for repositories whose tests live in several directories. Without it, pytest collects from the repository root. Exit code 2 means a usage or input error. `identities` reports an unknown feature as a problem and exits 1.

## Known limits

- **A failed manual record does not change the state.** An automated pass plus a `failed` manual record reports `PASSED`, with the failure in the detail text. A requirement whose only verification is a failed manual record reports `LINKED`. This follows the manual-records rule in `DESIGN.md`, but a manual failure does not block anything.
- **No command fails on FAILED evidence.** `report` exits 0 once it has computed states, whatever they are. Read its output to gate on evidence.
- **Validators are checked for existence only, and only for path-like selectors.** When the first token of a validator selector contains `/`, its file must exist. A bare command name is never checked. Validators are never run.
- **Commit SHAs match by prefix in either direction.** An artifact SHA that is a prefix of `--commit`, or the reverse, counts as the same commit. Use full 40-character SHAs in artifacts and `--commit`.
- **`check` imports test modules.** Collection runs `pytest --collect-only`, so module-level code in test files runs. Test bodies do not run.
- **Artifacts are trusted as written.** spec-evidence does not verify who produced a JUnit, TRX, or YAML result.

## Related work

Two earlier projects solve neighbouring problems. Neither is a base for this code, which shares under 5% of its lines with either, but both shaped the framing.

- [sminnee/spec-trace](https://github.com/sminnee/spec-trace) (MIT) is a traceability lint: tests cite `SPEC: path#keycode`, and the tool fails on orphaned, malformed and duplicate references. Its non-goals include running tests and measuring coverage. It is published on PyPI as `spec-trace`, which is why this project has a different name. This project differs by reading CI results pinned to commits and reporting evidence states.
- [Quratulain-bilal/spec-kit-trace](https://github.com/Quratulain-bilal/spec-kit-trace) (MIT) is a Spec Kit extension of four prompt commands (`/speckit.trace.build`, `gaps`, `orphans`, `report`) that build a requirement-to-test matrix from `spec.md` and the test suite. This project uses a different command namespace (`/speckit.evidence.*`), so both can be installed together. It differs by shipping a deterministic CLI and by consuming CI artifacts rather than matching IDs in test sources.

## Related

- [agentic-dev-stack](https://github.com/jaxver/agentic-dev-stack)
- [test-audit](https://github.com/jaxver/test-audit)
- [agent-guardrails](https://github.com/jaxver/agent-guardrails)

## Licence

MIT. See [LICENSE](LICENSE).
