#!/bin/sh
# Shared resolution helpers for the evidence Spec Kit extension.
#
# Sourced by the command scripts, never executed directly.
#
# One job: find the `spec-evidence` CLI, or fail loudly naming exactly what is
# missing. Nothing here reaches the network or reads a credential.

# A dependency the command needs is absent.
SPEC_EVIDENCE_EXIT_MISSING=1
# The invocation itself was wrong.
SPEC_EVIDENCE_EXIT_USAGE=2

evidence_fail() {
	printf 'evidence: %s\n' "$1" >&2
	exit "${2:-$SPEC_EVIDENCE_EXIT_MISSING}"
}

# Resolve the CLI once, in a fixed, documented order. No branch reaches the
# network: a missing CLI is reported, never fetched.
_evidence_cli_resolved=''

evidence_resolve_cli() {
	if [ -n "$_evidence_cli_resolved" ]; then
		return 0
	fi

	if [ -n "${SPEC_EVIDENCE_CLI:-}" ]; then
		[ -x "$SPEC_EVIDENCE_CLI" ] ||
			evidence_fail "SPEC_EVIDENCE_CLI is set to '$SPEC_EVIDENCE_CLI', but nothing executable exists there"
		_evidence_cli_resolved="$SPEC_EVIDENCE_CLI"
		return 0
	fi

	if command -v spec-evidence >/dev/null 2>&1; then
		_evidence_cli_resolved="$(command -v spec-evidence)"
		return 0
	fi

	if [ -n "${SPEC_EVIDENCE_DEV_CHECKOUT:-}" ]; then
		_candidate="$SPEC_EVIDENCE_DEV_CHECKOUT/.venv/bin/spec-evidence"
		if [ -x "$_candidate" ]; then
			_evidence_cli_resolved="$_candidate"
			return 0
		fi
	fi

	# A venv inside this extension's own source tree, so an installed-from-source
	# copy is usable before the CLI is published anywhere. Resolved relative to
	# this script, never to a hardcoded developer path: the extension is meant to
	# be installable by anyone. Only consulted if the tool is not on PATH.
	_evidence_dir="${_evidence_self_dir:-}"
	if [ -z "$_evidence_dir" ]; then
		_evidence_dir="${0%/*}"
		if [ "$_evidence_dir" = "$0" ]; then
			_evidence_dir='.'
		fi
	fi
	if _evidence_ext_root="$(CDPATH='' cd -- "$_evidence_dir/.." 2>/dev/null && pwd)"; then
		_candidate="$_evidence_ext_root/.venv/bin/spec-evidence"
		if [ -x "$_candidate" ]; then
			_evidence_cli_resolved="$_candidate"
			return 0
		fi
	fi

	evidence_fail "spec-evidence is not installed: put it on PATH, or set SPEC_EVIDENCE_CLI to its entry point"
}

# Run the resolved CLI, propagating its exit code verbatim. check and identities
# use 0 for clean and 1 for problems; report exits 0 once it has computed states,
# whatever they are; check, report, and propose use 2 for a usage or input error (identities reports an unknown feature as 1). Collapsing
# those would throw away the distinction a hook needs to act on.
evidence_cli() {
	evidence_resolve_cli
	"$_evidence_cli_resolved" "$@"
}

# The repository root: the git top level, so a command works from any subdir.
evidence_repo_root() {
	if [ -n "${SPEC_EVIDENCE_REPO_ROOT:-}" ]; then
		printf '%s\n' "$SPEC_EVIDENCE_REPO_ROOT"
		return 0
	fi
	# Distinguish "git is missing" from "not a repository": the two need
	# different fixes, and one message would send the reader to the wrong one.
	# `command -v` is a shell builtin, so it still answers on a minimal PATH.
	if ! command -v git >/dev/null 2>&1; then
		evidence_fail "git is not on PATH, so the repository root cannot be determined; set SPEC_EVIDENCE_REPO_ROOT"
	fi
	_evidence_top="$(git rev-parse --show-toplevel 2>/dev/null)" ||
		evidence_fail "not inside a git repository, and SPEC_EVIDENCE_REPO_ROOT is unset"
	printf '%s\n' "$_evidence_top"
}

# Feature arguments, or the current feature from .specify/feature.json.
#
# Spec Kit records the active feature there. Falling back to it means the hook
# surface works with no arguments, which is what a lifecycle hook can supply.
evidence_features() {
	if [ "$#" -gt 0 ]; then
		printf '%s\n' "$@"
		return 0
	fi

	_repo="$(evidence_repo_root)"
	_feature_json="$_repo/.specify/feature.json"
	if [ ! -f "$_feature_json" ]; then
		evidence_fail "no feature given, and $_feature_json does not exist to name the current one"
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
		evidence_fail "$_feature_json has no feature_directory field"

	# The CLI takes the feature name, not the path.
	basename "$_dir"
}

# The suite recipe config, if the repo has one.
evidence_suites_arg() {
	_repo="$(evidence_repo_root)"
	if [ -f "$_repo/spec-evidence.suites.yaml" ]; then
		printf '%s\n' "$_repo/spec-evidence.suites.yaml"
	fi
}
