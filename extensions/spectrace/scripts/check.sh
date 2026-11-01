#!/bin/sh
# speckit.spectrace.check — does every mapped selector name a real test?
#
# This is the `before_implement` hook target, so it writes nothing, ever.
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
# shellcheck disable=SC2046  # word-splitting a newline list is the intent
set -- $(spectrace_features "$@")

[ "$#" -gt 0 ] ||
	spectrace_fail "no feature to check"

_suites="$(spectrace_suites_arg)"
if [ -n "$_suites" ]; then
	spectrace_cli --repo-root "$_repo" check "$@" --suites "$_suites"
else
	spectrace_cli --repo-root "$_repo" check "$@"
fi
