"""Exercise the release gate against exact Git manifest revisions."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/acr-release-intent.py"


@pytest.mark.parametrize(
    ("candidate", "expected"),
    [
        ("version: 0.1.181\n", "requested=true\n"),
        ('"version": 0.1.181\n', "requested=true\n"),
        ('version: 0.1.181\n"version": 0.1.182\n', "must declare one top-level numeric version"),
        ("version: '0.1.180' # explicit\n", "requested=false\n"),
        ("version: 0.1.179\n", "must increase"),
        ("version: latest\n", "must declare one top-level numeric version"),
        ("version: 0.1.181\nversion: 0.1.182\n", "must declare one top-level numeric version"),
    ],
)
def test_release_intent(tmp_path, monkeypatch, candidate, expected):
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_AUTHOR_DATE", "2025-01-01T00:00:00Z")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2025-01-01T00:00:00Z")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.test")

    def commit(manifest):
        (tmp_path / "agent-plugin.yaml").write_text(manifest)
        git("add", "agent-plugin.yaml")
        git("commit", "-qm", "fixture", "--no-verify")
        return git("rev-parse", "HEAD")

    before = commit("version: 0.1.180\n")
    source = commit(candidate)
    # A dirty manifest must never stand in for the proposed commit.
    (tmp_path / "agent-plugin.yaml").write_text("version: 9.9.9\n")
    output = tmp_path / "output"
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=tmp_path,
        env={**os.environ, "BEFORE": before, "SOURCE_COMMIT": source, "GITHUB_OUTPUT": str(output)},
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
