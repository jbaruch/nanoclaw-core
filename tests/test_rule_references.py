"""Startup budget and skill-owned reference links for core issue #129."""

import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

RULE_REFERENCES = [
    ("core-behavior", "core-rule-details"),
    ("default-silence", "core-rule-details"),
    ("ground-truth", "core-rule-details"),
    ("telegram-protocol", "core-rule-details"),
    ("temporal-awareness", "current-tz"),
    ("context-recovery", "query-history"),
]


def test_all_declared_rules_fit_the_startup_budget():
    manifest = json.loads((ROOT / ".tessl-plugin/plugin.json").read_text())
    paths = set(manifest["rules"])
    assert paths == {path.relative_to(ROOT).as_posix() for path in (ROOT / "rules").glob("*.md")}
    assert paths
    for path in paths:
        assert (ROOT / path).stat().st_size <= 2000, path


def test_acr_and_tessl_versions_match():
    tessl = json.loads((ROOT / ".tessl-plugin/plugin.json").read_text())
    acr = (ROOT / "agent-plugin.yaml").read_text()
    versions = re.findall(
        r"""^version:[ \t]*['"]?([\d.]+)['"]?[ \t]*(?:#.*)?$""", acr, re.MULTILINE
    )
    assert versions == [tessl["version"]]


def test_acr_artifact_ids_are_unique_across_rules_and_skills():
    manifest = (ROOT / "agent-plugin.yaml").read_text()
    ids = re.findall(r"^    - id: (\S+)$", manifest, re.MULTILINE)
    assert {"open-work", "open-work-rule"} <= set(ids)
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("rule,owner", RULE_REFERENCES)
def test_rule_details_are_shipped_and_linked(rule, owner):
    reference = ROOT / f"skills/{owner}/references/{rule}.md"
    assert reference.is_file()
    manifest = json.loads((ROOT / ".tessl-plugin/plugin.json").read_text())
    assert f"skills/{owner}" in manifest["skills"]
    skill = (ROOT / f"skills/{owner}/SKILL.md").read_text()
    assert f"references/{rule}.md" in skill
    rule_text = (ROOT / f"rules/{rule}.md").read_text()
    assert reference.relative_to(ROOT).as_posix() in rule_text


def test_ground_truth_routes_host_opened_tabs_through_host():
    rule = " ".join((ROOT / "rules/ground-truth.md").read_text().split())
    assert "For Host-opened task tabs, use `close_task_browser_tab`." in rule

    reference = (ROOT / "skills/core-rule-details/references/ground-truth.md").read_text()
    host = reference.split("### Host-opened tabs\n", 1)[1].split("\n### ", 1)[0]
    assert "Call `close_task_browser_tab` once with the exact recorded `targetId`." in host
    assert "Never retry or fall back to `agent-browser tab close`." in host
    assert reference.count("`agent-browser --json tab close <tabId>`") == 1
    non_host = reference.split("### Independently authorized non-Host tabs\n", 1)[1]
    assert non_host.lstrip().startswith("Run `agent-browser --json tab close <tabId>` once")


def test_ground_truth_distinguishes_host_verification_from_cli_acknowledgement():
    reference = (ROOT / "skills/core-rule-details/references/ground-truth.md").read_text()
    host, non_host = reference.split("### Independently authorized non-Host tabs\n", 1)
    host = " ".join(host.split("### Host-opened tabs\n", 1)[1].split())
    assert 'Host result of `{"closed":true}` is proof' in host
    assert "Host verified that exact requested target absent" in host
    assert (
        "unavailable, refuses, fails, or returns an unknown or unverified outcome, "
        "record cleanup as unverified" in host
    )
    non_host = " ".join(non_host.split("\n### ", 1)[0].split())
    assert "A bare `closed: true` from the CLI" in non_host
    assert "missing, malformed, unsupported, or mismatched receipt leaves closure" in non_host
    assert "Do not retry or issue another close to obtain proof." in non_host


SKILL_SCRIPTS = [
    ("check-unanswered", {"check-unanswered.py"}),
    ("current-tz", {"read-current-tz.py"}),
    ("now-vs-deadline", {"now-vs-deadline.py"}),
    ("open-work", {"open-work.py"}),
    ("query-history", {"query-message-history.py", "resolve-telegram-link.py"}),
]


def assert_skill_commands_run(skill_file, scripts, cwd):
    skill = skill_file.read_text()
    assert "](references/installed-skill-root.md)" in skill
    blocks = re.findall(r"```bash\n(skill_file=.*\npython3 .+)\n```", skill)
    assert len(blocks) == len(scripts)
    discovered = set()
    for block in blocks:
        assignment, command = block.splitlines()
        assert assignment == 'skill_file="/absolute/path/to/loaded/SKILL.md"'
        _, operand, *_ = shlex.split(command)
        script = Path(operand).name
        discovered.add(script)
        # Supply the loaded path and use a help/guard path that needs no live services.
        invocation = f"skill_file={shlex.quote(str(skill_file))}\n"
        invocation += " ".join(command.split(maxsplit=2)[:2])
        env = os.environ.copy()
        env.pop("NANOCLAW_CHAT_JID", None)
        if script != "check-unanswered.py":
            invocation += " --help"
        result = subprocess.run(
            ["bash", "-c", invocation],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if script == "check-unanswered.py":
            assert result.returncode == 1, result.stderr
            assert json.loads(result.stdout)["wake_agent"] is False
        else:
            assert result.returncode == 0, result.stderr
            assert "usage:" in result.stdout.lower()
    assert discovered == scripts


@pytest.mark.parametrize("name,scripts", SKILL_SCRIPTS)
@pytest.mark.parametrize(
    "layout",
    [
        ".claude/skills/acr__jbaruch__nanoclaw-core__{name}",
        ".codex/skills/acr__jbaruch__nanoclaw-core__{name}",
        ".claude/skills/tessl__{name}",
    ],
)
def test_skill_commands_use_the_loaded_skill_path(name, scripts, layout, tmp_path):
    skill_dir = tmp_path / "installed project" / layout.format(name=name)
    if skill_dir.name.startswith("tessl__"):
        package_dir = skill_dir.parents[2] / ".tessl/plugins/jbaruch/nanoclaw-core/skills"
        shutil.copytree(ROOT / "skills" / name, package_dir / name)
        skill_dir.parent.mkdir(parents=True)
        skill_dir.symlink_to(package_dir / name, target_is_directory=True)
    else:
        shutil.copytree(ROOT / "skills" / name, skill_dir)
    assert_skill_commands_run(skill_dir / "SKILL.md", scripts, tmp_path)


def test_legacy_tables_rule_pointer_is_repo_relative():
    target = "skills/query-history/references/legacy-tables.md"
    rule = (ROOT / "rules/default-silence.md").read_text()
    assert f"`{target}`" in rule
    assert (ROOT / target).is_file()


def test_authored_paths_do_not_depend_on_tessl_layout():
    files = [ROOT / "README.md", *ROOT.glob("rules/*.md"), *ROOT.glob("skills/*/SKILL.md")]
    for file in files:
        assert ".tessl/plugins/" not in file.read_text(), file


def test_acknowledgement_does_not_describe_removed_react_first_hook():
    rule = (ROOT / "rules/telegram-protocol.md").read_text()
    ack = rule.split("## Acknowledgement\n", 1)[1].split("\n## ", 1)[0]
    assert "react-first" not in ack
    assert "only to upgrade" not in ack
    assert "live status" in ack
    assert "React →" not in ack


def test_harness_nudge_is_a_scoped_internal_only_narration_exception():
    rule = (ROOT / "rules/default-silence.md").read_text()
    scheduled = rule.split("## Scheduled wakes\n", 1)[1].split("\n## ", 1)[0]
    assert "- Narrow exception for the harness nudge.\n" in scheduled
    exception = scheduled.split("- Narrow exception for the harness nudge.\n", 1)[1]
    preconditions, reset = exception.split("\n- ", 1)
    scope, response, delivery = preconditions.splitlines()
    assert scope.startswith("  1. ")
    assert "The user hasn't heard from you in a while" in scope
    assert "say in a few words what you're doing” is not a user message" in scope
    assert response == "  2. Use one `<internal>` line; keep working."
    assert delivery == "  3. No plain text, `send_message` or reactions in any session or chat."
    assert reset.startswith(
        "In every other case, never narrate work or decisions not to respond, "
        "in any language or notation."
    )
    assert "- Never narrate work or decisions not to respond" not in rule


def test_threading_bypasses_do_not_exempt_user_responses():
    rule = (ROOT / "rules/telegram-protocol.md").read_text()
    threading = rule.split("## Reply threading\n", 1)[1].split("\n## ", 1)[0]
    bullets = [line for line in threading.splitlines() if line.startswith("- ")]
    hook = next(line for line in bullets if "`reply-threading-enforcement`" in line)
    assert all(term in hook for term in ("`pin: true`", "`sender`", "maintenance"))
    responses = next(line for line in bullets if "Every response to a user message" in line)
    assert "`reply_to`" in responses
    assert '<message id="...">' in responses
    assert "unsolicited output may stand alone" in responses


def test_context_recovery_routes_helper_contract_to_skill():
    rule = (ROOT / "rules/context-recovery.md").read_text()
    skill = (ROOT / "skills/query-history/SKILL.md").read_text()
    helper = "scripts/query-message-history.py"
    assert 'Skill(skill: "query-history")' in rule
    assert helper not in rule
    assert helper in skill


def test_history_search_has_no_mandatory_reference_prerequisite():
    skill = (ROOT / "skills/query-history/SKILL.md").read_text()
    before_query = skill.split("## Step 1 — Search message history\n", 1)[1].split("```bash", 1)[0]
    assert before_query.strip() == "Run the helper with at least one filter set:"


def test_open_work_rule_routes_helper_contract_to_skill():
    rule = (ROOT / "rules/open-work.md").read_text()
    manifest = json.loads((ROOT / ".tessl-plugin/plugin.json").read_text())
    assert "rules/open-work.md" in manifest["rules"]
    assert "skills/open-work" in manifest["skills"]
    assert 'Skill(skill: "open-work")' in rule
    assert "scripts/open-work.py" not in rule
    assert rule.startswith("---\nalwaysApply: true\n---\n")
    assert len(rule.encode()) <= 1500
