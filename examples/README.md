# spec-evidence example

A small synthetic feature that the top-level README quickstart runs against. Nothing
here comes from a real project.

- `widgets.py`, `tests/`: the code under test and its pytest tests. `pytest.ini` keeps
  test selectors relative to this directory.
- `specs/001-widget-api/`: `spec.md` (requirements), `tasks.md` (test references that
  `propose` harvests), and `trace.yaml` (the reviewed mapping).
- `artifacts/evidence/test-results/`: sample CI results, hand-written in JUnit XML and
  `extra-results.yaml`, pinned to two made-up commit SHAs. A real CI job produces these.

Run from the repository root:

```bash
spec-evidence --repo-root examples check 001-widget-api
```
