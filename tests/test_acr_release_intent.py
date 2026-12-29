"""Exercise the release gate against exact Git manifest revisions."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/acr-release-intent.py"


def git_env(home: Path) -> dict[str, str]:
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_DATE": "2025-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2025-01-01T00:00:00Z",
    }


@pytest.mark.parametrize(
    ("candidate", "tessl", "expected"),
    [
        ("version: 0.1.182\n", "0.1.182", "requested=true\n"),
        ("version: 0.1.181\n", "0.1.181", "Tessl release version must increase"),
        ('"version": 0.1.1000\n', "0.1.1000", "requested=true\n"),
        (
            'version: 0.1.181\n"version": 0.1.182\n',
            "0.1.181",
            "must declare one top-level numeric version",
        ),
        ("version: '0.1.180' # explicit\n", "0.1.181", "must increase"),
        ("version: 0.1.181\n", "0.1.182", "must match"),
        ("version: 0.1.179\n", "0.1.181", "must increase"),
        ("version: latest\n", "0.1.181", "must declare one top-level numeric version"),
        (
            "version: 0.1.181\nversion: 0.1.182\n",
            "0.1.181",
            "must declare one top-level numeric version",
        ),
    ],
)
def test_release_intent(tmp_path, candidate, tessl, expected):
    env = git_env(tmp_path)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, env=env, text=True).strip()

    git("init", "-q")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.test")

    def commit(manifest):
        (tmp_path / "agent-plugin.yaml").write_text(manifest)
        git("add", "agent-plugin.yaml")
        git("commit", "--allow-empty", "-qm", "fixture", "--no-verify")
        return git("rev-parse", "HEAD")

    (tmp_path / ".tessl-plugin").mkdir()
    plugin = tmp_path / ".tessl-plugin/plugin.json"
    plugin.write_text(json.dumps({"version": "0.1.181"}))
    git("add", ".tessl-plugin/plugin.json")
    before = commit("version: 0.1.180\n")
    plugin.write_text(json.dumps({"version": tessl}))
    git("add", ".tessl-plugin/plugin.json")
    source = commit(candidate)
    plugin.write_text(json.dumps({"version": "9.9.9"}))
    # A dirty manifest must never stand in for the proposed commit.
    (tmp_path / "agent-plugin.yaml").write_text("version: 9.9.9\n")
    output = tmp_path / "output"
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=tmp_path,
        env={**env, "BEFORE": before, "SOURCE_COMMIT": source, "GITHUB_OUTPUT": str(output)},
        capture_output=True,
        text=True,
        check=False,
    )
    if not expected.startswith("requested="):
        assert result.returncode != 0
        assert expected in result.stderr
        assert not output.exists()
    else:
        assert result.returncode == 0, result.stderr
        assert output.read_text() == expected
