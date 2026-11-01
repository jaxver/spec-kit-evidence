---
description: "Statically validate a feature's trace mapping: every requirement ID parses, every selector resolves to a real test or validator. Read-only."
scripts:
  sh: scripts/check.sh
---

# evidence — is the mapping real?

Answers one question about `specs/<feature>/trace.yaml`: does every selector in
it name something that actually exists?

This is the honesty check on the mapping. A mapping that references a
nonexistent test is worse than no mapping — it reads as verification while
proving nothing. `check` resolves every selector against the real collection:

| kind | resolves against |
|---|---|
| `pytest` | the suite's collected node IDs (via `--collect-only`) |
| `xunit` | test classes/methods discovered in `.cs` sources |
| `validator` | the executable script on disk |
| `uijourney` | the journey id in the host's behavior file |

This is the `before_implement` hook target, and it is read-only.

## User Input

$ARGUMENTS

## Steps

1. Treat any arguments as feature names. With none, the current feature from
   `.specify/feature.json` is used.
2. Run `{SCRIPT}`.
3. Read the output:
   - `FAIL <problem>` — a mapping problem (unknown kind, malformed entry, a
     selector that resolves to nothing), a requirement ID that does not appear
     in the spec, or a missing `trace.yaml`. Exit code 1.
   - `<feature>: PASS` — every selector resolves.
4. Report the result in the feature's own terms. Name each requirement whose
   selector does not resolve, and say what the selector was trying to reach.
   Do not fix it by deleting the entry: an unresolvable selector is either a
   renamed/removed test (update the selector) or a requirement that never had
   real verification (that is a finding, and it belongs in review).

## Notes

- Read-only: this command is reachable from the `before_implement` hook, so it
  must never write.
- A feature with no `trace.yaml` fails. That is deliberate: silence would read
  as coverage. The remedy is to run `/speckit.evidence.propose`, review the
  candidate, and commit it.
- Collection needs the suites configured; without a `spec-evidence.suites.yaml`
  the default suite is the repo-root pytest run. A selector belonging to
  another suite may then read as unresolvable — that is a configuration gap,
  not a mapping defect, and the `kind: pytest` unresolved message will say so.
- Exit code 1 means findings exist. Exit code 2 is a usage error.
