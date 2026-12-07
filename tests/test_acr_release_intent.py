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
        ('version: 0.1.181\n"version": 0.1.182\n', None),
        ("version: '0.1.180' # explicit\n", "requested=false\n"),
        ("version: 0.1.179\n", None),
        ("version: latest\n", None),
        ("version: 0.1.181\nversion: 0.1.182\n", None),
    ],
)
def test_release_intent(tmp_path, candidate, expected):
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
    output = tmp_path / "output"
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=tmp_path,
        env={**os.environ, "BEFORE": before, "SOURCE_COMMIT": source, "GITHUB_OUTPUT": str(output)},
        capture_output=True,
        text=True,
        check=False,
    )
    if expected is None:
        assert result.returncode != 0
        assert not output.exists()
    else:
        assert result.returncode == 0, result.stderr
        assert output.read_text() == expected
