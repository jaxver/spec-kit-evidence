#!/bin/sh
# speckit.spectrace.propose — offer a candidate trace.yaml from the docs.
#
# This is the `after_implement` hook target and the only command in this
# extension that can write. Two guards make that safe to reach from a hook:
#
#   1. It writes only when asked. Called with no --write it prints to stdout.
#   2. With --write it refuses to touch an existing mapping unless --force is
#      passed, so an agent-driven lifecycle run cannot silently discard the
#      reviewed mapping and replace it with regenerated candidates.
set -eu
# Locate the shared library without external tools: `dirname` lives on PATH,
# and a hook surface must not break because PATH is minimal or broken.
_spectrace_self_dir="${0%/*}"
if [ "$_spectrace_self_dir" = "$0" ]; then
	_spectrace_self_dir='.'
fi
. "$(CDPATH='' cd -- "$_spectrace_self_dir" && pwd)/spectrace-lib.sh"

_repo="$(spectrace_repo_root)"

_write=''
_force=''
while [ "$#" -gt 0 ]; do
	case "$1" in
	--write)
		[ "$#" -ge 2 ] || spectrace_fail "--write needs a path" "$SPECTRACE_EXIT_USAGE"
		_write="$2"
		shift 2
		;;
	--force)
		_force='--force'
		shift
		;;
	--)
		shift
		break
		;;
	*)
		break
		;;
	esac
done

# shellcheck disable=SC2046  # word-splitting a newline list is the intent
set -- $(spectrace_features "$@")
[ "$#" -gt 0 ] ||
	spectrace_fail "no feature to propose for"

[ "$#" -eq 1 ] ||
	spectrace_fail "propose takes exactly one feature, got $#" "$SPECTRACE_EXIT_USAGE"

_suites="$(spectrace_suites_arg)"

# Build the argument list explicitly: --force only ever accompanies --write.
if [ -n "$_write" ]; then
	# shellcheck disable=SC2086
	if [ -n "$_suites" ]; then
		spectrace_cli --repo-root "$_repo" propose "$1" --write "$_write" $_force --suites "$_suites"
	else
		spectrace_cli --repo-root "$_repo" propose "$1" --write "$_write" $_force
	fi
else
	if [ -n "$_suites" ]; then
		spectrace_cli --repo-root "$_repo" propose "$1" --suites "$_suites"
	else
		spectrace_cli --repo-root "$_repo" propose "$1"
	fi
fi
