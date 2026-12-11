#!/usr/bin/env python3
"""
Durable queue of owner-accepted work that outlives the session.

Invoked from `rules/open-work.md`. Session tasks and compaction
summaries die with a session reset; this file does not. An item is
added when the owner accepts work that will not finish in the current
turn and removed only when the last step is delivered and verified.

Usage:
    python3 .../open-work.py add "Draft the conference abstract" --ref 48213
    python3 .../open-work.py done 3
    python3 .../open-work.py list

State file: /workspace/group/open-work.json (env OPEN_WORK_FILE
overrides it):
    {"schema_version": 1, "next_id": N, "items": [{id, text, ref, added}]}

Output (stdout, single-line JSON):
    add  -> the item (the already-open one when TEXT+REF repeats)
    done -> the removed item
    list -> {"items": [...]} oldest first

Exit codes:
    0 — success.
    2 — bad input: usage error, empty TEXT, or `done` on an id that is
        not open. Diagnostic on stderr, no JSON.
    1 — I/O failure, or a state file that is corrupt or of an unknown
        schema version. The file is never overwritten in that case.
"""

import argparse
import contextlib
import datetime
import fcntl
import json
import os
import sys
import tempfile

DEFAULT_PATH = "/workspace/group/open-work.json"
SCHEMA_VERSION = 1


class StateError(Exception):
    """The state file exists but cannot be trusted."""


class InputError(Exception):
    """The caller asked for something that cannot be done."""


def state_path() -> str:
    return os.environ.get("OPEN_WORK_FILE") or DEFAULT_PATH


def load(path: str) -> dict:
    """Read the state; a missing file is an empty queue."""
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except FileNotFoundError:
        return {"schema_version": SCHEMA_VERSION, "next_id": 1, "items": []}
    fix = f"inspect {path}, repair it or move it aside, then retry"
    try:
        state = json.loads(raw)
    except ValueError as e:
        raise StateError(f"{path} is not valid JSON ({e}); {fix}") from e
    if not isinstance(state, dict) or state.get("schema_version") != SCHEMA_VERSION:
        raise StateError(f"{path} is not schema_version {SCHEMA_VERSION}; {fix}")
    items = state.get("items")
    next_id = state.get("next_id")
    well_formed = (
        isinstance(items, list)
        and isinstance(next_id, int)
        and not isinstance(next_id, bool)
        and all(
            isinstance(i, dict) and isinstance(i.get("id"), str) and isinstance(i.get("text"), str)
            for i in items
        )
    )
    if not well_formed:
        raise StateError(f"{path} has a malformed next_id or items; {fix}")
    return state


def save(path: str, state: dict) -> None:
    """Replace the state atomically: temp file in the same directory, then rename."""
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".open-work-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


@contextlib.contextmanager
def locked(path: str):
    """Serialize writers. The lock lives beside the state file because
    `os.replace` swaps the state file's inode on every write."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def add(path: str, text: str, ref, now: datetime.datetime) -> dict:
    text = text.strip()
    ref = (ref or "").strip() or None
    if not text:
        raise InputError("TEXT is empty")
    with locked(path):
        state = load(path)
        for item in state["items"]:
            if item["text"] == text and item.get("ref") == ref:
                return item
        item = {
            "id": str(state["next_id"]),
            "text": text,
            "ref": ref,
            "added": now.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        state["items"].append(item)
        state["next_id"] += 1
        save(path, state)
        return item


def done(path: str, item_id: str) -> dict:
    with locked(path):
        state = load(path)
        for index, item in enumerate(state["items"]):
            if item["id"] == item_id:
                del state["items"][index]
                save(path, state)
                return item
    raise InputError(f"no open item with id {item_id!r}; run `list` for the open ids")


def parse_args(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Durable queue of owner-accepted work that outlives the session.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_add = sub.add_parser("add", help="Open an item (no duplicate for the same TEXT+REF).")
    p_add.add_argument("text", metavar="TEXT", help="What was accepted, self-contained.")
    p_add.add_argument("--ref", help="Owner message id / card number that accepted the work.")
    p_done = sub.add_parser("done", help="Close an item once delivered and verified.")
    p_done.add_argument("id", metavar="ID")
    sub.add_parser("list", help="Print the open items, oldest first.")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    path = state_path()
    try:
        if args.command == "add":
            result = add(path, args.text, args.ref, datetime.datetime.now(datetime.UTC))
        elif args.command == "done":
            result = done(path, args.id.strip())
        else:
            result = {"items": load(path)["items"]}
    except InputError as e:
        sys.stderr.write(f"Usage error: {e}.\n")
        return 2
    except StateError as e:
        sys.stderr.write(f"State error: {e}. The file was left untouched.\n")
        return 1
    except OSError as e:
        sys.stderr.write(f"I/O error on {path}: {e}.\n")
        return 1
    # Item text is often non-ASCII; escape it so the JSON prints under any locale.
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
