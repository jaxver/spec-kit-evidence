# spectrace — Spec Kit extension

**Version:** 0.1.0 · **Provides:** 4 commands, 3 hooks

Requirement-to-evidence traceability for the [Spec Kit](https://github.com/github/spec-kit)
loop.

Spec Kit takes you from `specify` to `plan` to `tasks` to `implement`. What it
does not do is answer the question every review eventually asks: **which
requirements have executable verification, and did that verification pass for
the code under review?**

Convergence workflows detect unfinished work. CI runs tests. Nothing joins the
two per requirement — so "FR-003 is covered" stays a claim nobody can check.

This extension joins them, without leaving git.

## What it adds

| Command | What it does | Writes |
|---|---|---|
| `/speckit.spectrace.identities` | Reports whether a spec carries keyed requirements (`FR-###`, `SC-###`, `US<n>/AC<m>`) and whether every ID it references is defined somewhere | no |
| `/speckit.spectrace.check` | Statically validates `trace.yaml`: test selectors must resolve to a collected pytest test or an xUnit source; validator and journey selectors are checked against repository files and never run | no |
| `/speckit.spectrace.propose` | Generates a candidate `trace.yaml` from requirement IDs and test references colocated in the feature's own docs | only with `--write`, and never over an existing file without `--force` |
| `/speckit.spectrace.report` | Merges the mapping with CI result artifacts into per-requirement evidence states, downgrading evidence from an earlier commit to `STALE` | no |

Plus three hooks:

| Hook | Command | Optional |
|---|---|---|
| `after_tasks` | `identities` | no — a spec that reaches tasks with no keyed requirements has already broken the contract later stages rely on |
| `before_implement` | `check` | no — cheap early warning that a mapped selector does not resolve |
| `after_implement` | `propose` | **yes** — see below |

## The evidence states

`report` assigns each requirement one of six states. The interesting ones are
the two a coverage percentage hides:

| state | meaning |
|---|---|
| `UNMAPPED` | no mapping entry — nothing claims to verify this |
| `LINKED` | only manual verifications are mapped; a human record is never an automated pass |
| `PASSED` | the test ran and passed, at this commit |
| `FAILED` | the test ran and failed |
| `BLOCKED` | cannot evaluate: no artifact for a selector, a skipped or not-run test, an artifact without a commit SHA, an unresolvable selector, or a manual record marked `blocked` |
| `STALE` | evidence exists, but from an **earlier** commit |

`LINKED` is not `PASSED` — a reference is not a result. `STALE` is not `PASSED`
— yesterday's green says nothing about today's code. A tool that reported a
single coverage number would have to collapse both distinctions.

A `failed` manual record appears in the report's detail text and does not change the state. An automated pass plus a failed manual record still reports `PASSED`.

## What it deliberately will not do

**It does not guess which test proves which requirement.** `propose` harvests
exactly one thing: a line in your feature docs that cites a requirement ID and a
test together. That rule is deterministic — same input, same output — and it is
narrow on purpose. Inferring intent from test names would produce a mapping that
reads like verification while being a guess, which is worse than no mapping.

The consequence is honest and worth stating plainly: **`propose` output is a
candidate, not a mapping.** Each link is a colocation in prose. Commit it only
after `check` passes on every selector and a human has confirmed the claims.

**It does not claim a passing test proves the requirement.** It reports the
state of the evidence. Judgment stays with review.

## Requirements

- Spec Kit `>=0.13.0,<1.2.0`
- The `spec-trace` CLI, resolved in this order: `SPECTRACE_CLI` (its entry point), `spec-trace` on `PATH`, then `.venv/bin/spec-trace` under `SPECTRACE_DEV_CHECKOUT` or this extension's own checkout

The extension shells out to that CLI and adds nothing to your repo beyond the
commands and hooks above. If the CLI is missing, every command fails loudly
naming what is missing — it never silently succeeds.

If the repository root contains `spec-trace.suites.yaml`, the wrappers pass it to `check`, `report`, and `propose` as `--suites`.

## Install

```bash
specify extension add --dev /path/to/spec-trace/extensions/spectrace
```

Run it from a Spec Kit project root, with the path to this checkout. Spec Kit 1.2 and later are refused by the `speckit_version` bound above (`Compatibility Error: Extension requires spec-kit >=0.13.0,<1.2.0`). On Spec Kit 1.1.3 the install prints `⚠ Configuration may be required`. This extension has no configuration templates, so that message is generic and can be ignored.

## Background

This extension is the Spec Kit surface of the [spec-trace](https://github.com/jaxver/spec-trace)
tool. `trace.yaml` — the feature-scoped mapping file — is the shared contract
between the CLI and this extension; the manifest and command bodies here only
wire the CLI into the lifecycle.

## License

MIT
