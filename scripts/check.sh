#!/bin/sh
# speckit.evidence.check — does every mapped selector name a real test?
#
# This is the `before_implement` hook target, so it writes nothing, ever.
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
# shellcheck disable=SC2046  # word-splitting a newline list is the intent
set -- $(evidence_features "$@")

[ "$#" -gt 0 ] ||
	evidence_fail "no feature to check"

_suites="$(evidence_suites_arg)"
if [ -n "$_suites" ]; then
	evidence_cli --repo-root "$_repo" check "$@" --suites "$_suites"
else
	evidence_cli --repo-root "$_repo" check "$@"
fi
