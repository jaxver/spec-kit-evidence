# AGENTS.md — spec-trace

## Project

Standalone tool: requirement-to-evidence traceability for Spec Kit features.
Design contract: `README.md` and `DESIGN.md`. Read both before changing behaviour.

## Conventions

- Conventional Commits, subject ≤ 100 chars.
- TDD: write the failing test first; every accepted behaviour ships with a test.
- Review each new test for an assertion that cannot fail.
- Python 3.11+, stdlib + pyyaml only. No new runtime dependency without a recorded reason.
- Terse output. Write findings to files, not chat walls.

## Setup

```bash
cd spec-trace
python3 -m venv .venv        # Python 3.11 or later
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Console script: `.venv/bin/spec-trace` (`check`, `report`, `identities`, `propose`).

## Layout

- `src/spec_trace/`: parser, mapping, check, report, identities, propose, states, suites, cli.
- `tests/`: unit and contract tests. `tests/fixtures/` holds synthetic spec fixtures.
- `examples/`: synthetic feature `001-widget-api`, used by the README quickstart and `tests/test_example.py`. Its artifacts stay tracked; the root `/artifacts/` is ignored.
- `extensions/spectrace/`: Spec Kit extension. Shell wrappers around the CLI, manifest, command docs, and its own tests.

`pytest` with no arguments runs both `tests/` and `extensions/spectrace/tests/`.
