"""Telegram links never resolve across chats or guess a missing platform ID."""

import json
import os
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
def lookup(tmp_path, monkeypatch):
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
                (CHAT, "bot-card", "2", None, "17", "Review card"),
                (CHAT, "owner-answer:button", None, "2", None, "clicked"),
                (CHAT, "2", "2", None, "17", "Review card"),
                (CHAT, "owner-answer:foreign", None, "3", None, "clicked"),
                (CHAT, "4", "4", None, None, "A"),
                (CHAT, "bot-conflict", "4", None, None, "B"),
                (CHAT, "owner-answer:conflict", None, "4", None, "clicked"),
                ("tg:-1009876", "3", "3", None, "17", "Other chat"),
                (CHAT, "bot-without-id", None, None, None, "No ID"),
            ],
        )
    monkeypatch.setenv("NANOCLAW_DB", str(db))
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
        ("2", "17/2", "17", "Review card", False),
        ("bot-card", "17/2", "17", "Review card", False),
        ("owner-answer:button", "17/2", "17", "Review card", True),
    ],
)
def test_link_matches_the_card(lookup, ref, path, topic, preview, button):
    assert lookup(ref) == (
        0,
        {
            "url": f"https://t.me/c/1234567890/{path}",
            "chat_jid": CHAT,
            "topic": topic,
            "preview": preview,
            "linked_button_card": button,
        },
    )


@pytest.mark.parametrize(
    ("username", "prefix"),
    [("PublicForum", "PublicForum"), (None, "c/1234567890"), ("x/unsafe", "c/1234567890")],
)
@pytest.mark.parametrize(("ref", "suffix"), [("5", "5"), ("owner-answer:button", "17/2")])
def test_link_uses_only_the_current_chats_verified_username(lookup, username, prefix, ref, suffix):
    with sqlite3.connect(os.environ["NANOCLAW_DB"]) as conn:
        conn.execute("CREATE TABLE chats (jid TEXT PRIMARY KEY, username TEXT)")
        conn.execute("INSERT INTO chats VALUES (?, ?)", (CHAT, username))
        conn.execute("INSERT INTO chats VALUES (?, ?)", ("tg:-1009876", "OtherGroup"))
    status, result = lookup(ref)
    assert status == 0
    assert result["url"] == f"https://t.me/{prefix}/{suffix}"


@pytest.mark.parametrize(
    "ref", ["3", "missing", "bot-without-id", "4", "owner-answer:foreign", "owner-answer:conflict"]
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
