#!/bin/sh
# speckit.evidence.report — merge a mapping with CI result artifacts into
# per-requirement evidence states. Read-only: never a hook target, and it
# writes nothing.
set -eu
# Locate the shared library without external tools: `dirname` lives on PATH,
# and a hook surface must not break because PATH is minimal or broken.
_evidence_self_dir="${0%/*}"
if [ "$_evidence_self_dir" = "$0" ]; then
	_evidence_self_dir='.'
fi
. "$(CDPATH='' cd -- "$_evidence_self_dir" && pwd)/evidence-lib.sh"

evidence_resolve_cli   # report a missing CLI before anything else
_repo="$(evidence_repo_root)"
_commit="${SPEC_EVIDENCE_COMMIT:-HEAD}"

# shellcheck disable=SC2046  # word-splitting a newline list is the intent
set -- $(evidence_features "$@")
[ "$#" -gt 0 ] ||
	evidence_fail "no feature to report on"

[ "$#" -eq 1 ] ||
	evidence_fail "report takes exactly one feature, got $#" "$SPEC_EVIDENCE_EXIT_USAGE"

_suites="$(evidence_suites_arg)"
if [ -n "$_suites" ]; then
	evidence_cli --repo-root "$_repo" report "$1" --commit "$_commit" --suites "$_suites"
else
	evidence_cli --repo-root "$_repo" report "$1" --commit "$_commit"
fi
