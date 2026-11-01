---
description: "Merge a trace mapping with CI result artifacts into per-requirement evidence states, downgrading evidence from an earlier commit to STALE. Read-only."
scripts:
  sh: scripts/report.sh
---

# evidence — what is the evidence, really?

Answers the question the whole tool exists for: *for each requirement, what does
the evidence actually say — and does it still answer for this commit?*

`check` says the mapping is well-formed. `report` says what the evidence amounts
to. It joins each requirement's mapped selectors to the test-result artifacts CI
produced, and assigns one of six states:

| state | meaning |
|---|---|
| `UNMAPPED` | no mapping entry — nothing claims to verify this |
| `LINKED` | only manual verification is mapped; a recorded manual result is still not `PASSED` |
| `PASSED` | every automated verification passed at this commit |
| `FAILED` | an automated verification ran and failed at this commit |
| `BLOCKED` | an automated verification has no artifact, was skipped or not executed, has no recorded commit, or names a test that does not resolve |
| `STALE` | evidence exists, but from an **earlier** commit |

The two states that matter most are the ones a coverage percentage hides:
`LINKED` is not `PASSED` (a reference is not a result), and `STALE` is not
`PASSED` (yesterday's green is not evidence about today's code).

## User Input

$ARGUMENTS

## Steps

1. Treat any arguments as feature names. With none, the current feature from
   `.specify/feature.json` is used.
2. Run `{SCRIPT}`. It reads the artifacts directory (default
   `artifacts/evidence/test-results/`) and the commit to pin against.
3. Read the per-requirement lines, then the summary. Report in the feature's own
   terms:
   - Which requirements are `UNMAPPED` — these have no verification and are the
     findings worth acting on first.
   - Which are `STALE` — evidence predates the code under review. Say which
     commit the evidence came from. This is the state CI cannot show you.
   - Which are `LINKED`: only manual verification is mapped, and nothing automated backs them.
   - Anything `BLOCKED`, with the reason (the reason is the useful part). A named test that did not execute is not coverage.
4. Do not present `PASSED` as proof the requirement is *satisfied*. It means the
   named test passed. That is a narrower and more useful claim.

## Notes

- Read-only, and never a hook target: it reports on artifacts CI produced, so
  it never needs to write.
- Set the commit with `SPEC_EVIDENCE_COMMIT` (default `HEAD`). Pinning to the SHA
  CI ran against is what makes the STALE determination meaningful.
- With no artifacts present, every automated verification reports `BLOCKED`
  (`no artifact for ...`), and manual-only requirements report `LINKED`. Nothing
  fails, but an empty artifacts directory shows many `BLOCKED` lines, not a clean report.
- Exit code 0 once the states are computed, whatever they are: `FAILED` and `BLOCKED` do not change the exit code. Exit code 2 is a usage or input error.
