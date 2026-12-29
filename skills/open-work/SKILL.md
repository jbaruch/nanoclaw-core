---
name: open-work
description: Durable queue of owner-accepted work that survives session resets and compaction. The mandated path for `rules/open-work.md` — add an item when the owner accepts work that will not finish this turn, list the queue before ending a turn and at every session start, close an item only once it is delivered and verified.
---

# open-work Skill

Process steps in order. Do not skip ahead.

Keeps owner-accepted work in `/workspace/group/open-work.json`, outside the context, so a reset or a newer message cannot sink it. Session tasks and compaction summaries are not durable; this file is.

For helper lookup, use the [installed skill root contract](references/installed-skill-root.md).

## Step 1 — Read the queue

```bash
skill_file="/absolute/path/to/loaded/SKILL.md"
python3 "${skill_file%/*}/scripts/open-work.py" list
```

Prints `{"items":[...]}`, oldest first. Each item is `{id, text, ref, added}`; `added` is UTC ISO8601. After handling a newer message, resume the interrupted item before the pre-exit check. At that check, read the list and end the turn with any remaining items queued.
At session start, resume the oldest item that is not waiting on the owner, if any, and finish here.
For an add or close, proceed immediately to Step 2. On failure, use Step 3.

## Step 2 — Add or close with the same helper

Replace `list` in the Step 1 command with one of:

| Arguments | When | Prints |
|-----------|------|--------|
| `add "TEXT" --ref REF` | The owner accepted work that will not finish this turn, before starting it | The item |
| `done ID` | The last step is delivered and verified, or the owner cancelled the item | The removed item |

- `TEXT` must stand alone for a session with no memory of this one: what to produce, for whom, where the inputs are.
- `REF` is the owner message id or card number that accepted the work.
- Repeating `add` with the same `TEXT` and `REF` returns the open item; it never duplicates.

Proceed immediately to Step 3.

## Step 3 — Act on the result

- Exit 0: single-line JSON on stdout. After `add`, start the newly accepted work. After `done`, first resume the item this work interrupted if it is still open and ready. Otherwise resume the oldest item that is not waiting on the owner, if any.
- Exit 2: bad input — usage error, empty `TEXT`, or `done` on an id that is not open. Correct the arguments and retry. For an unknown id, use `list` to verify which item to close.
- Exit 1: I/O failure, or a corrupt or unknown-version state file. The helper never overwrites it; report the stderr message to the owner instead of deleting the file.

Finish here.
