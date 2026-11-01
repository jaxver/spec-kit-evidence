---
description: "Generate a candidate trace.yaml from requirement IDs and test references colocated in the feature docs. Writes nothing unless asked."
scripts:
  sh: scripts/propose.sh
---

# spectrace — propose a mapping

Generates a candidate `specs/<feature>/trace.yaml` by harvesting one thing: **a
line in the feature's own docs that cites a requirement ID and a test together.**

That is the whole rule. It is deterministic — same input, same output — and it
deliberately does not guess. A tool that inferred "this test probably proves
FR-003" from a name would be lying with confidence.

## Where the links come from

Every `*.md` in `specs/<feature>/` is read: `spec.md`, `plan.md`, `tasks.md`, and
any other design doc. A line like

```
- **FR-003**: token rotation `tests/test_auth.py::test_rotates_token`
```

creates the link `FR-003 -> pytest tests/test_auth.py::test_rotates_token`.
A file-level reference (`tests/test_auth.py`) expands to every collected node ID
in that file. A test mentioned on a line with **no** requirement ID is ignored —
there is nothing to link it to. A requirement that no line links is listed under the
`unlinked` key, which is the coverage-review agenda rather than a failure.

## User Input

$ARGUMENTS

## Steps

1. Treat any arguments as feature names. With none, the current feature from
   `.specify/feature.json` is used.
2. Run `{SCRIPT}`. It prints the candidate YAML to stdout. It writes a file only
   when given `--write <path>`; with `--force` it will overwrite an existing
   file, and **without `--force` it refuses to touch one.**
3. Review what it produced before committing anything:
   - Each link is a *colocation in prose*, not proof of intent. The mapping is a
     claim about verification; only a human can confirm the claim.
   - Run `/speckit.spectrace.check` on the candidate. Every selector must
     resolve before the mapping is worth committing.
   - The `unlinked` list is the honest part of the output. Those requirements have
     no cited test. Decide per requirement: write the missing test, cite the
     existing one, or record it as legitimately unverifiable. Do not delete them
     from the list to make it look complete.
4. Only after review, write and commit. A typical flow writes to the candidate
   path first and moves it into place deliberately:
   `{SCRIPT} <feature> --write specs/<feature>/trace.yaml` (add `--force` only
   when you have read the diff and mean to replace the reviewed mapping).

## Notes

- This is the only command in this extension that can write, and both guards
  are load-bearing rather than incidental: it is reachable from the optional
  `after_implement` hook, so it must be unable to discard reviewed work.
- Called with no `--write` (what the hook does) it prints to stdout and touches
  nothing on disk.
- Exit code 2 covers a usage error and the refuse-to-overwrite case.
- Requires `spec.md` to exist. A feature with no spec has no requirements to
  key onto, and that is reported rather than producing an empty mapping.
