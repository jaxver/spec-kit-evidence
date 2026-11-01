---
description: "Report whether a spec carries keyed requirements (FR-/SC-/US-AC) and whether every ID it references is defined. Read-only."
scripts:
  sh: scripts/identities.sh
---

# evidence — does this spec have identities?

Answers one question: can anything key onto this spec at all?

A spec without requirement IDs is invisible to every downstream tool — nothing
can map a test to `FR-003` if `FR-003` was never written down. This command
finds that at authoring time, before mappings and coverage work build on sand.

This is the `after_tasks` hook target, and it is read-only.

## User Input

$ARGUMENTS

## Steps

1. Treat any arguments as feature names (directory names under `specs/`). With
   none, the current feature from `.specify/feature.json` is used.
2. Run `{SCRIPT}`.
3. Read the output. One line per feature, plus problems and warnings on stderr:
   - `FAIL <problem>` — the spec has **no** keyed requirements, is missing
     `spec.md`, or references an ID that no spec defines. Exit code 1.
   - `WARN <warning>` — the reference resolves, but only because *another*
     feature's spec defines it. That is legitimate cross-spec coupling and
     worth seeing; it is not a failure.
   - `PASS (n keyed requirements)` — clean.
4. If it fails, the fix is in the spec, not in this tool: add the missing
   identifiers. Do not invent IDs in the mapping to work around a spec that
   has none.

## Notes

- Read-only, and that is load-bearing rather than incidental: this command is
  reachable from the `after_tasks` hook, so it must never write.
- Exit code 1 means findings exist, or something the command needs is missing: the
  `spec-evidence` CLI, or a feature to check (no argument and no `.specify/feature.json`).
  The report is still complete. Exit code 2 is a usage error.
- Configuration: `SPEC_EVIDENCE_CLI` (explicit path to the `spec-evidence` entry
  point), `SPEC_EVIDENCE_REPO_ROOT` (override the git top level).
