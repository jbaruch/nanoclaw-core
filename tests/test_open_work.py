"""Tests for skills/open-work/scripts/open-work.py — the durable queue
`rules/open-work.md` mandates for owner-accepted work.

CLI calls use an isolated queue file and expose stdout, stderr and exit status.
"""

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from .conftest import _load

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "skills/open-work/scripts/open-work.py"


@pytest.fixture
def queue(tmp_path):
    """Return (run, state_file); `run(*args)` gives (exit, payload, stderr)."""
    state_file = tmp_path / "open-work.json"

    def run(*args):
        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), *args],
            env={**os.environ, "OPEN_WORK_FILE": str(state_file)},
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        payload = json.loads(result.stdout) if result.stdout.strip() else None
        return result.returncode, payload, result.stderr

    return run, state_file


def test_list_on_missing_file_is_empty_and_creates_nothing(queue):
    run, state_file = queue
    assert run("list") == (0, {"items": []}, "")
    assert not state_file.exists()


def test_add_then_list_then_done(queue):
    run, state_file = queue
    rc, item, _ = run("add", "Черновик доклада", "--ref", "48213")
    assert rc == 0
    assert item["id"] == "1"
    assert item["text"] == "Черновик доклада"
    assert item["ref"] == "48213"
    assert item["added"].endswith("Z")

    assert run("list") == (0, {"items": [item]}, "")
    stored = json.loads(state_file.read_text(encoding="utf-8"))
    assert stored == {"schema_version": 1, "next_id": 2, "items": [item]}

    assert run("done", "1") == (0, item, "")
    assert run("list") == (0, {"items": []}, "")


def test_add_without_ref_stores_null(queue):
    run, _ = queue
    rc, item, _ = run("add", "Clean up the tabs")
    assert rc == 0
    assert item["ref"] is None


def test_same_text_and_ref_is_not_duplicated(queue, monkeypatch, capsys):
    run, state_file = queue
    module = _load("open_work", "skills/open-work/scripts/open-work.py")
    monkeypatch.setenv("OPEN_WORK_FILE", str(state_file))
    accepted = datetime.datetime(2025, 1, 1, 22, tzinfo=datetime.UTC)
    clock = Mock(UTC=datetime.UTC)
    clock.datetime.now.return_value = accepted
    monkeypatch.setattr(module, "datetime", clock)

    assert module.main(["add", "Draft the abstract", "--ref", "card-7"]) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["added"] == "2025-01-01T22:00:00Z"

    clock.datetime.now.return_value = accepted + datetime.timedelta(days=1)
    assert module.main(["add", "  Draft the abstract  ", "--ref", "card-7"]) == 0
    duplicate = capsys.readouterr()
    assert duplicate.err == ""
    assert json.loads(duplicate.out) == first
    assert run("list") == (0, {"items": [first]}, "")


def test_same_text_with_a_different_ref_is_a_new_item(queue):
    run, _ = queue
    _, first, _ = run("add", "Draft the abstract", "--ref", "card-7")
    _, second, _ = run("add", "Draft the abstract", "--ref", "card-8")
    assert second["id"] != first["id"]
    assert len(run("list")[1]["items"]) == 2


def test_list_is_oldest_first_and_ids_are_never_reused(queue):
    run, _ = queue
    for text in ("first", "second", "third"):
        run("add", text)
    assert run("done", "3")[0] == 0
    _, fourth, _ = run("add", "fourth")
    assert fourth["id"] == "4"
    items = run("list")[1]["items"]
    assert [i["text"] for i in items] == ["first", "second", "fourth"]
    assert [i["id"] for i in items] == ["1", "2", "4"]
    assert run("done", "2") == (0, items[1], "")
    assert run("list") == (0, {"items": [items[0], items[2]]}, "")


def test_done_unknown_id_exits_2_and_changes_nothing(queue):
    run, state_file = queue
    run("add", "only item")
    before = state_file.read_bytes()
    rc, payload, err = run("done", "99")
    assert rc == 2
    assert payload is None
    assert "99" in err
    assert state_file.read_bytes() == before


def test_empty_text_exits_2(queue):
    run, state_file = queue
    rc, payload, err = run("add", "   ")
    assert rc == 2
    assert payload is None
    assert "TEXT is empty" in err
    assert not state_file.exists()


def test_missing_subcommand_exits_2(queue):
    run, _ = queue
    rc, payload, _ = run()
    assert rc == 2
    assert payload is None


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        "[]",
        '{"schema_version": 2, "next_id": 1, "items": []}',
        '{"schema_version": 1, "next_id": "1", "items": []}',
        '{"schema_version": 1, "next_id": 2, "items": ["oops"]}',
    ],
)
@pytest.mark.parametrize("args", [("list",), ("add", "new work"), ("done", "1")])
def test_untrusted_state_file_exits_1_and_is_left_untouched(queue, content, args):
    run, state_file = queue
    state_file.write_text(content)
    rc, payload, err = run(*args)
    assert rc == 1
    assert payload is None
    assert str(state_file) in err
    assert "left untouched" in err
    assert state_file.read_text() == content


def test_unwritable_location_exits_1(queue, tmp_path):
    run, state_file = queue
    state_file.mkdir()
    rc, payload, err = run("add", "work")
    assert rc == 1
    assert payload is None
    assert "I/O error" in err


def test_no_temp_files_are_left_behind(queue, tmp_path):
    run, state_file = queue
    assert run("add", "work")[0] == 0
    assert run("done", "1")[0] == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        state_file.name,
        state_file.name + ".lock",
    ]
