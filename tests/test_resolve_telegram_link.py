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
                (CHAT, "owner-answer:general", None, "5", None, "clicked"),
                (CHAT, "bot-card", "2", None, "17", "Review card"),
                (CHAT, "owner-answer:button", None, "2", None, "clicked"),
                (CHAT, "2", "2", None, "17", "Review card"),
                (CHAT, "owner-answer:foreign", None, "3", None, "clicked"),
                (CHAT, "4", "4", None, None, "A"),
                (CHAT, "bot-conflict", "4", None, None, "B"),
                (CHAT, "owner-answer:conflict", None, "4", None, "clicked"),
                ("tg:-1009876", "3", "3", None, "17", "Other chat"),
                (CHAT, "bot-without-id", None, None, None, "No ID"),
                (CHAT, "bad-thread", "6", None, "invalid", "Bad topic"),
            ],
        )
    return db


@pytest.fixture
def lookup(history_db, monkeypatch):
    monkeypatch.setenv("NANOCLAW_DB", str(history_db))
    monkeypatch.setenv("NANOCLAW_CHAT_JID", CHAT)

    def run(ref):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), ref], check=False, capture_output=True, text=True
        )
        if result.returncode == 1:
            assert result.stderr.strip()
        return result.returncode, json.loads(result.stdout)

    return run


@pytest.mark.parametrize(
    ("ref", "path", "topic", "preview", "button"),
    [
        ("1", "1", None, "General", False),
        ("5", "5", "1", "Forum General", False),
        ("owner-answer:general", "5", "1", "Forum General", True),
        ("2", "17/2", "17", "Review card", False),
        ("bot-card", "17/2", "17", "Review card", False),
        ("owner-answer:button", "17/2", "17", "Review card", True),
    ],
)
@pytest.mark.parametrize("username", [None, "Public_Group"])
def test_link_matches_the_card(history_db, lookup, ref, path, topic, preview, button, username):
    with sqlite3.connect(history_db) as conn:
        conn.execute("CREATE TABLE chats (jid TEXT PRIMARY KEY, name TEXT, username TEXT)")
        conn.execute("INSERT INTO chats VALUES (?, 'ChatTitle', ?)", (CHAT, username))
    destination = username or "c/1234567890"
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
    "schema,current_row",
    [
        ("jid TEXT PRIMARY KEY, name TEXT", (CHAT, "LooksLikeAUsername")),
        ("jid TEXT PRIMARY KEY, name TEXT, username TEXT", None),
        ("jid TEXT PRIMARY KEY, name TEXT, username TEXT", (CHAT, "ChatTitle", "")),
        ("jid TEXT PRIMARY KEY, name TEXT, username TEXT", (CHAT, "ChatTitle", "@BadName")),
        ("jid TEXT PRIMARY KEY, name TEXT, username TEXT", (CHAT, "ChatTitle", "Bad/Name")),
    ],
)
def test_unavailable_username_uses_numeric_link(history_db, lookup, schema, current_row):
    with sqlite3.connect(history_db) as conn:
        conn.execute(f"CREATE TABLE chats ({schema})")
        if current_row is not None:
            placeholders = ", ".join("?" for _ in current_row)
            conn.execute(f"INSERT INTO chats VALUES ({placeholders})", current_row)
        if "username TEXT" in schema:
            conn.execute("INSERT INTO chats VALUES ('tg:-1009876', 'Other', 'OtherPublic')")
    assert lookup("owner-answer:button") == (
        0,
        {
            "url": "https://t.me/c/1234567890/17/2",
            "chat_jid": CHAT,
            "topic": "17",
            "preview": "Review card",
            "linked_button_card": True,
        },
    )


@pytest.mark.parametrize(
    "ref",
    [
        "3",
        "missing",
        "bot-without-id",
        "4",
        "owner-answer:foreign",
        "owner-answer:conflict",
        "bad-thread",
    ],
)
def test_unverified_reference_does_not_produce_a_link(lookup, ref):
    code, result = lookup(ref)
    assert code == 1
    assert set(result) == {"error"}


def test_non_telegram_chat_is_refused(lookup, monkeypatch):
    monkeypatch.setenv("NANOCLAW_CHAT_JID", "whatsapp:example")
    code, result = lookup("1")
    assert code == 1
    assert set(result) == {"error"}
