"""Contract tests for the spectrace Spec Kit extension manifest.

`extension.yml` is the installation contract `specify extension add` reads.
These tests dogfood it against Spec Kit's documented schema: id/version/command
patterns, referenced files exist, hook events are valid and point at declared
commands, and the one writing command is unreachable from a mandatory hook.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "extension.yml"

ID_RE = re.compile(r"^[a-z0-9-]+$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
# Spec Kit's valid lifecycle hook events.
VALID_EVENTS = {
    f"{when}_{cmd}"
    for when in ("before", "after")
    for cmd in (
        "specify",
        "plan",
        "tasks",
        "implement",
        "analyze",
        "checklist",
        "clarify",
        "constitution",
        "taskstoissues",
    )
}
# Commands that must never write, because a mandatory hook can reach them.
READ_ONLY_HOOK_COMMANDS = {"speckit.spectrace.identities", "speckit.spectrace.check"}


def _manifest() -> dict:
    return yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_exists_and_schema_version():
    assert MANIFEST.is_file(), "extension.yml must exist at the extension root"
    assert _manifest()["schema_version"] == "1.0"


def test_extension_identity_is_contract_valid():
    ext = _manifest()["extension"]
    assert ID_RE.match(ext["id"]), f"id {ext['id']!r} must match ^[a-z0-9-]+$"
    assert VERSION_RE.match(ext["version"]), "version must be plain X.Y.Z"
    assert 0 < len(ext["description"]) < 200
    assert ext["license"] == "MIT"


def test_command_names_and_files_resolve():
    m = _manifest()
    ext_id = m["extension"]["id"]
    name_re = re.compile(rf"^speckit\.{re.escape(ext_id)}\.[a-z0-9-]+$")
    for c in m["provides"]["commands"]:
        assert name_re.match(c["name"]), f"command {c['name']!r} must be speckit.{ext_id}.<sub>"
        assert (ROOT / c["file"]).is_file(), f"command file missing: {c['file']}"


def test_hooks_are_valid_events_pointing_at_declared_commands():
    m = _manifest()
    declared = {c["name"] for c in m["provides"]["commands"]}
    for event, spec in m["hooks"].items():
        assert event in VALID_EVENTS, f"unknown hook event {event!r}"
        assert spec["command"] in declared, (
            f"hook {event} points at undeclared command {spec['command']!r}"
        )


def test_writing_command_is_never_reachable_from_a_mandatory_hook():
    """The load-bearing boundary: `propose` writes, so it must stay optional.

    `auto_execute_hooks: true` fires mandatory hooks without consent. A mandatory
    propose would regenerate the reviewed mapping on every lifecycle run and
    silently discard the review. Optional-and-refusing-to-overwrite is what makes
    offering it from a hook safe.
    """
    for event, spec in _manifest()["hooks"].items():
        if spec["command"] == "speckit.spectrace.propose":
            assert spec.get("optional") is True, (
                f"hook {event} makes the writing command mandatory"
            )


def test_read_only_hooks_are_marked_mandatory_not_optional():
    """The enforcement surface: identities and check only read, so they may block."""
    hooks = _manifest()["hooks"]
    by_command = {spec["command"]: spec for spec in hooks.values()}
    for command in READ_ONLY_HOOK_COMMANDS:
        assert command in by_command, f"no hook wired for {command}"
        assert by_command[command].get("optional") is False, (
            f"{command} is read-only and should be a mandatory hook"
        )


def test_enforcement_hooks_land_on_the_documented_events():
    """Identities after tasks, check before implement — the two early gates."""
    hooks = _manifest()["hooks"]
    assert hooks["after_tasks"]["command"] == "speckit.spectrace.identities"
    assert hooks["before_implement"]["command"] == "speckit.spectrace.check"


def test_command_scripts_are_executable_and_exist():
    for md in sorted((ROOT / "commands").glob("*.md")):
        text = md.read_text(encoding="utf-8")
        match = re.search(r"^scripts:\n\s+sh:\s*(\S+)", text, re.MULTILINE)
        assert match, f"{md.name} declares no sh script"
        script = ROOT / match.group(1)
        assert script.is_file(), f"{md.name} points at missing {match.group(1)}"
        assert script.stat().st_mode & 0o111, f"{script} is not executable"


def test_no_command_body_writes_without_the_guard():
    """Every script that shells out to `propose --write` must pass --force through."""
    script = (ROOT / "scripts" / "propose.sh").read_text(encoding="utf-8")
    assert "--force" in script, "propose.sh must forward --force"
    assert "refus" in script.lower() or "cannot silently" in script.lower(), (
        "propose.sh must document the refuse-to-overwrite guard"
    )


def test_readme_header_matches_the_manifest():
    """The published README header must not understate the shipped surface.

    A catalog reviewer reads README.md at the documentation URL, so a stale
    'Version: X · Provides: N commands' line misrepresents the release even when
    the body is correct. This pins that header to `extension.yml`.
    """
    m = _manifest()
    header = next(
        ln for ln in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        if ln.startswith("**Version:**")
    )
    assert f"**Version:** {m['extension']['version']}" in header, (
        f"README header version drifted from the manifest ({m['extension']['version']}): {header!r}"
    )
    n_commands = len(m["provides"]["commands"])
    n_hooks = len(m["hooks"])
    assert f"{n_commands} commands, {n_hooks} hooks" in header, (
        f"README header must advertise {n_commands} commands, {n_hooks} hooks: {header!r}"
    )
