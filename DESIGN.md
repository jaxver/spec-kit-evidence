# spec-evidence design notes

Companion to README.md. Records the contract the implementation follows.

## Artifact model

### Requirement identifiers (parsed from `specs/<feature>/spec.md`)

- `FR-###` functional requirements, optionally with one lowercase suffix (`FR-009a`)
- `SC-###` success criteria, optionally with one lowercase suffix (`SC-002b`)
- `US<n>/AC<m>` acceptance scenarios inside user stories
- Requirement text is captured with the ID for report rendering.

Parsing must tolerate the existing free-form spec style (headings, tables,
bullet lists). Nothing in the spec may need to change for the parser to work.

### Mapping file (feature-scoped, hand-maintained, agent-proposed)

Location: `specs/<feature>/trace.yaml` (committed with the feature).

```yaml
# specs/001-widget-api/trace.yaml (illustrative)
requirements:
  FR-001:
    verifies:
      - kind: pytest
        selector: "tests/test_contract_parity.py::test_openapi_matches_generation"
      - kind: validator
        selector: "tools/check_schema.py --check"
  SC-002:
    verifies:
      - kind: xunit
        selector: "FullyQualifiedName~CatalogueContractTests"
      - kind: uijourney
        selector: "journeys.yaml#journey=checkout-close"
  US1/AC2:
    verifies:
      - kind: xunit
        selector: "FullyQualifiedName~SerializationTests"
        note: "needs a Windows runner"
```

`kind` is one of `pytest | xunit | validator | uijourney | manual`. `manual`
entries can never reach `PASSED` from CI artifacts; their best state is
`LINKED` (or `BLOCKED` with a reason).

### CI result artifacts

| Source | Consumes | Yields |
|---|---|---|
| pytest | JUnit XML (`--junitxml`) | per-test outcome + commit SHA |
| xUnit | TRX (`--logger trx`) | per-test outcome + commit SHA |
| validators | exit code captured by the runner | pass/fail + commit SHA |
| UI journeys | journey runner report | per-journey outcome + commit SHA |

The report takes `--commit SHA` (default: HEAD). Evidence whose recorded SHA
differs from the requested commit is `STALE`, not `PASSED`.

## Evidence-state resolution order

1. Requirement parsed from spec? No → report as spec-authoring gap (out of scope of states).
2. Mapping entry exists? No → `UNMAPPED`.
3. Every referenced identity resolves (test exists in the repo)? No → mapping
   is invalid; `check` fails; report marks the requirement `BLOCKED` (invalid reference).
4. Result artifact for the resolved identity at the requested commit?
   - all passed → `PASSED`
   - any failed → `FAILED`
   - any missing/skipped-by-environment → `BLOCKED` (with which evidence and why)
5. Artifact exists but from an earlier SHA → `STALE`.

A requirement with several verifications is `PASSED` only when all executable
verifications passed at the requested commit. A `manual` entry recorded as `blocked`
makes the requirement `BLOCKED`. Other `manual` records do not change the state;
they appear in the report's detail text.

## `check` vs `report`

- `check`: pure static validation (IDs well-formed, mapping entries reference
  existing requirements, selectors resolve to real tests in the repo). Fast;
  suitable for a pre-push hook, scoped to changed features.
- `report`: `check` + artifact merging + state computation. Slower; CI-shaped.

## Non-goals (v0)

- No coverage inference from test names or heuristics.
- No automatic mapping generation committed without human/agent review
  followed by re-validation.
- No claim that a passing test proves requirement semantics; the tool surfaces
  evidence, judgment stays with review.
- No persistent history service; artifacts are re-read per invocation.
