#!/bin/sh
# speckit.spectrace.identities — do the specs carry keyed requirements, and do
# the IDs they reference exist?
#
# This is the `after_tasks` hook target, so it writes nothing, ever.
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

spectrace_cli --repo-root "$_repo" identities "$@"
