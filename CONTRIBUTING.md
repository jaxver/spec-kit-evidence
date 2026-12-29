# Contributing

## Development Setup

Python 3.11+ is required. Following the README, create a virtual environment in the repository root and install the package with dev extras:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Checks

Run the test suite and linter before opening a pull request:

```bash
.venv/bin/pytest -q
.venv/bin/ruff check src tests
```

Note: `.venv` lives in the repository root on purpose. Extension script tests must pass in that layout as well as when no sibling `.venv` exists.

## Commits and Pull Requests

- Use [Conventional Commits](https://www.conventionalcommits.org/) (`type(scope): imperative summary`, subject <= 100 characters).
- Keep pull requests focused and include tests for behavior changes.
- Do not add new runtime dependencies without a recorded rationale (stdlib + `pyyaml` only).
- Ensure CI passes on Python 3.11 and 3.12.
