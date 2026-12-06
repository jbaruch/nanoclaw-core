"""Telegram links never resolve across chats or guess a missing platform ID."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills/query-history/scripts/resolve-telegram-link.py"
)
CHAT = "tg:-1001234567890"
OTHER_CHAT = "tg:-1009876"
PUBLIC_USERNAME = "synthetic_group_42"
NUMERIC_PATH = "c/1234567890"


@pytest.fixture
def history_db(tmp_path):
    db = tmp_path / "history.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute(
            """CREATE TABLE messages (
                chat_jid TEXT, id TEXT, telegram_message_id TEXT,
                reply_to_message_id TEXT, thread_id TEXT, content TEXT)"""
        )
        conn.executemany(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
            [
                (CHAT, "1", "1", None, None, "General"),
                (CHAT, "5", "5", None, "1", "Forum General"),
                (CHAT, "bot-general", "6", None, "1", "General card"),
                (CHAT, "owner-answer:general", None, "5", None, "clicked"),
                (CHAT, "bot-card", "2", None, "17", "Review card"),
                (CHAT, "owner-answer:button", None, "2", "18", "clicked"),
                (CHAT, "2", "2", None, "17", "Review card"),
                (CHAT, "owner-answer:foreign", None, "3", None, "clicked"),
                (CHAT, "4", "4", None, None, "A"),
                (CHAT, "bot-conflict", "4", None, None, "B"),
                (CHAT, "owner-answer:conflict", None, "4", None, "clicked"),
                (OTHER_CHAT, "3", "3", None, "17", "Other chat"),
                (CHAT, "bot-without-id", None, None, None, "No ID"),
                (CHAT, "bot-bad-id", "not-a-number", None, None, "Invalid ID"),
                (CHAT, "7", "7", None, "bad/topic", "Invalid topic"),
                ("whatsapp:example", "1", "1", None, None, "Not a Telegram message"),
            ],
        )
    return db


@pytest.fixture
def lookup(history_db, monkeypatch):
    monkeypatch.setenv("NANOCLAW_DB", str(history_db))
    monkeypatch.setenv("NANOCLAW_CHAT_JID", CHAT)

    def run(ref):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), ref],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 1:
            assert result.stderr.strip()
        assert len(result.stdout.splitlines()) == 1
        return result.returncode, json.loads(result.stdout)

    return run


def write_chat_metadata(db, username, *, include_current=True, other_username="another_group"):
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE chats (jid TEXT PRIMARY KEY, name TEXT, username TEXT)")
        conn.execute("INSERT INTO chats VALUES (?, ?, ?)", (OTHER_CHAT, "Other", other_username))
        if include_current:
            conn.execute(
                "INSERT INTO chats VALUES (?, ?, ?)", (CHAT, "synthetic_title_42", username)
            )


@pytest.mark.parametrize("destination", [NUMERIC_PATH, PUBLIC_USERNAME], ids=["private", "public"])
@pytest.mark.parametrize(
    ("ref", "path", "topic", "preview", "button"),
    [
        ("1", "1", None, "General", False),
        ("5", "5", "1", "Forum General", False),
        ("bot-general", "6", "1", "General card", False),
        ("owner-answer:general", "5", "1", "Forum General", True),
        ("2", "17/2", "17", "Review card", False),
        ("bot-card", "17/2", "17", "Review card", False),
        ("owner-answer:button", "17/2", "17", "Review card", True),
    ],
)
def test_link_matches_the_card(history_db, lookup, destination, ref, path, topic, preview, button):
    if destination == PUBLIC_USERNAME:
        write_chat_metadata(history_db, PUBLIC_USERNAME)
    assert lookup(ref) == (
        0,
        {
            "url": f"https://t.me/{destination}/{path}",
            "chat_jid": CHAT,
            "topic": topic,
            "preview": preview,
            "linked_button_card": button,
        },
    )


@pytest.mark.parametrize(
    ("username", "include_current"),
    [(None, False), (None, True), ("", True), ("bad/user", True), ("@synthetic_group_42", True)],
)
def test_unavailable_username_falls_back_to_numeric_link(
    history_db, lookup, username, include_current
):
    write_chat_metadata(history_db, username, include_current=include_current)
    code, result = lookup("2")
    assert code == 0
    assert result["url"] == f"https://t.me/{NUMERIC_PATH}/17/2"


def test_conflicting_public_alias_links_original_card_by_numeric_chat(history_db, lookup):
    write_chat_metadata(history_db, PUBLIC_USERNAME, other_username=PUBLIC_USERNAME.upper())
    code, result = lookup("owner-answer:button")
    assert code == 0
    assert result["url"] == f"https://t.me/{NUMERIC_PATH}/17/2"
    assert result["linked_button_card"] is True


def test_legacy_chats_table_without_username(history_db, lookup):
    with sqlite3.connect(history_db) as conn:
        conn.execute("CREATE TABLE chats (jid TEXT PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO chats VALUES (?, ?)", (CHAT, PUBLIC_USERNAME))
    code, result = lookup("5")
    assert code == 0
    assert result["url"] == f"https://t.me/{NUMERIC_PATH}/5"


@pytest.mark.parametrize(
    "ref",
    [
        "3",
        "missing",
        "bot-without-id",
        "bot-bad-id",
        "7",
        "4",
        "owner-answer:foreign",
        "owner-answer:conflict",
    ],
)
def test_unverified_reference_does_not_produce_a_link(history_db, lookup, ref):
    write_chat_metadata(history_db, PUBLIC_USERNAME)
    code, result = lookup(ref)
    assert code == 1
    assert set(result) == {"error"}


@pytest.mark.parametrize("chat", ["whatsapp:example", "slack:example", "tg:1234", ""])
def test_chat_without_supported_telegram_group_id_is_refused(lookup, monkeypatch, chat):
    monkeypatch.setenv("NANOCLAW_CHAT_JID", chat)
    code, result = lookup("1")
    assert code == 1
    assert set(result) == {"error"}


def test_missing_database_is_not_created(lookup, monkeypatch, tmp_path):
    missing = tmp_path / "missing.sqlite"
    monkeypatch.setenv("NANOCLAW_DB", str(missing))
    assert lookup("1") == (1, {"error": "Cannot read the host message store."})
    assert not missing.exists()
