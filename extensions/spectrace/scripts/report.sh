#!/bin/sh
# speckit.spectrace.report — merge a mapping with CI result artifacts into
# per-requirement evidence states. Read-only: never a hook target, and it
# writes nothing.
set -eu
# Locate the shared library without external tools: `dirname` lives on PATH,
# and a hook surface must not break because PATH is minimal or broken.
_spectrace_self_dir="${0%/*}"
if [ "$_spectrace_self_dir" = "$0" ]; then
	_spectrace_self_dir='.'
fi
. "$(CDPATH='' cd -- "$_spectrace_self_dir" && pwd)/spectrace-lib.sh"

spectrace_resolve_cli   # report a missing CLI before anything else
_repo="$(spectrace_repo_root)"
_commit="${SPECTRACE_COMMIT:-HEAD}"

# shellcheck disable=SC2046  # word-splitting a newline list is the intent
set -- $(spectrace_features "$@")
[ "$#" -gt 0 ] ||
	spectrace_fail "no feature to report on"

[ "$#" -eq 1 ] ||
	spectrace_fail "report takes exactly one feature, got $#" "$SPECTRACE_EXIT_USAGE"

_suites="$(spectrace_suites_arg)"
if [ -n "$_suites" ]; then
	spectrace_cli --repo-root "$_repo" report "$1" --commit "$_commit" --suites "$_suites"
else
	spectrace_cli --repo-root "$_repo" report "$1" --commit "$_commit"
fi
