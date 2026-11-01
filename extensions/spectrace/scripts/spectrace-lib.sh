#!/bin/sh
# Shared resolution helpers for the spectrace Spec Kit extension.
#
# Sourced by the command scripts, never executed directly.
#
# One job: find the `spec-trace` CLI, or fail loudly naming exactly what is
# missing. Nothing here reaches the network or reads a credential.

# A dependency the command needs is absent.
SPECTRACE_EXIT_MISSING=1
# The invocation itself was wrong.
SPECTRACE_EXIT_USAGE=2

spectrace_fail() {
	printf 'spectrace: %s\n' "$1" >&2
	exit "${2:-$SPECTRACE_EXIT_MISSING}"
}

# Resolve the CLI once, in a fixed, documented order. No branch reaches the
# network: a missing CLI is reported, never fetched.
_spectrace_cli_resolved=''

spectrace_resolve_cli() {
	if [ -n "$_spectrace_cli_resolved" ]; then
		return 0
	fi

	if [ -n "${SPECTRACE_CLI:-}" ]; then
		[ -x "$SPECTRACE_CLI" ] ||
			spectrace_fail "SPECTRACE_CLI is set to '$SPECTRACE_CLI', but nothing executable exists there"
		_spectrace_cli_resolved="$SPECTRACE_CLI"
		return 0
	fi

	if command -v spec-trace >/dev/null 2>&1; then
		_spectrace_cli_resolved="$(command -v spec-trace)"
		return 0
	fi

	# A venv inside this extension's own source tree, so an installed-from-source
	# copy is usable before the CLI is published anywhere. Resolved relative to
	# this script, never to a hardcoded developer path: the extension is meant to
	# be installable by anyone. Only consulted if the tool is not on PATH.
	_spectrace_ext_root="$(CDPATH='' cd -- "${0%/*}/.." && pwd)"
	for _candidate in \
		"${SPECTRACE_DEV_CHECKOUT:-}/.venv/bin/spec-trace" \
		"$_spectrace_ext_root/.venv/bin/spec-trace"; do
		if [ -n "$_candidate" ] && [ -x "$_candidate" ]; then
			_spectrace_cli_resolved="$_candidate"
			return 0
		fi
	done

	spectrace_fail "spec-trace is not installed: put it on PATH, or set SPECTRACE_CLI to its entry point"
}

# Run the resolved CLI, propagating its exit code verbatim. check and identities
# use 0 for clean and 1 for problems; report exits 0 once it has computed states,
# whatever they are; check, report, and propose use 2 for a usage or input error (identities reports an unknown feature as 1). Collapsing
# those would throw away the distinction a hook needs to act on.
spectrace_cli() {
	spectrace_resolve_cli
	"$_spectrace_cli_resolved" "$@"
}

# The repository root: the git top level, so a command works from any subdir.
spectrace_repo_root() {
	if [ -n "${SPECTRACE_REPO_ROOT:-}" ]; then
		printf '%s\n' "$SPECTRACE_REPO_ROOT"
		return 0
	fi
	# Distinguish "git is missing" from "not a repository": the two need
	# different fixes, and one message would send the reader to the wrong one.
	# `command -v` is a shell builtin, so it still answers on a minimal PATH.
	if ! command -v git >/dev/null 2>&1; then
		spectrace_fail "git is not on PATH, so the repository root cannot be determined; set SPECTRACE_REPO_ROOT"
	fi
	_spectrace_top="$(git rev-parse --show-toplevel 2>/dev/null)" ||
		spectrace_fail "not inside a git repository, and SPECTRACE_REPO_ROOT is unset"
	printf '%s\n' "$_spectrace_top"
}

# Feature arguments, or the current feature from .specify/feature.json.
#
# Spec Kit records the active feature there. Falling back to it means the hook
# surface works with no arguments, which is what a lifecycle hook can supply.
spectrace_features() {
	if [ "$#" -gt 0 ]; then
		printf '%s\n' "$@"
		return 0
	fi

	_repo="$(spectrace_repo_root)"
	_feature_json="$_repo/.specify/feature.json"
	if [ ! -f "$_feature_json" ]; then
		spectrace_fail "no feature given, and $_feature_json does not exist to name the current one"
	fi

	# Parse without jq: the field this needs is a single string, and pulling in
	# a JSON dependency for one field would make the hook surface fragile for
	# no gain. Prefer python when present, else sed.
	if command -v python3 >/dev/null 2>&1; then
		_dir="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["feature_directory"])' "$_feature_json" 2>/dev/null)" || true
	else
		_dir="$(sed -n 's/.*"feature_directory"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$_feature_json")"
	fi

	[ -n "$_dir" ] ||
		spectrace_fail "$_feature_json has no feature_directory field"

	# The CLI takes the feature name, not the path.
	basename "$_dir"
}

# The suite recipe config, if the repo has one.
spectrace_suites_arg() {
	_repo="$(spectrace_repo_root)"
	if [ -f "$_repo/spec-trace.suites.yaml" ]; then
		printf '%s\n' "$_repo/spec-trace.suites.yaml"
	fi
}
