# Security Policy

## Reporting a Vulnerability

Please report security vulnerabilities privately through GitHub Security Advisories (Private Vulnerability Reporting) for [`jaxver/spec-kit-evidence`](https://github.com/jaxver/spec-kit-evidence/security/advisories/new).

Do not open a public issue for a suspected vulnerability. Include a clear description of the issue, reproduction steps, and affected commit or version.

## Scope Notes

- `spec-evidence check` runs `pytest --collect-only` using the active Python interpreter, which imports test modules and executes module-level code (test bodies do not run). Only run `spec-evidence check` on trusted repositories.
- Result artifacts (JUnit XML, TRX, and `extra-results.yaml`) are trusted as written; `spec-evidence` does not verify artifact provenance or signatures.
