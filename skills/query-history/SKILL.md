---
name: query-history
description: Search past chat history by keyword or sender, or resolve a Telegram message or card link. Use when the user references past messages, after context compaction, after a session nuke, or anywhere `rules/context-recovery.md` requires checking the message history before claiming lost context.
---

# Query Message History Skill

This skill is an action router — pick the step that matches the user's intent and execute only that step. Do not run other steps; do not parallelize.

For helper lookup, use the [installed skill root contract](references/installed-skill-root.md).

## Step 1 — Search message history

Run the helper with at least one filter set:

```bash
skill_file="/absolute/path/to/loaded/SKILL.md"
python3 "${skill_file%/*}/scripts/query-message-history.py" --keyword "<text>"
```

Provide at least one of `--keyword <text>` (matches `content`) or `--sender <name>` (matches `sender_name`); both can be combined and AND together. `--limit N` defaults to 20 and is capped at 50 rows per `rules/query-size-limits.md` — the script rejects higher values at exit 2. `--offset N` (default 0, negative rejected at exit 2) pages past earlier batches when a result set exceeds the row cap. Chat scope comes from the `NANOCLAW_CHAT_JID` env var, set automatically inside every container; no chat selection happens at the call site. The script wraps `LIKE` matches with explicit escape, so user-supplied `%` / `_` / `\` characters match literally. The DB is opened read-only via `file:…?mode=ro`, so a missing or mistyped `NANOCLAW_DB` fails at connect time rather than silently creating a bogus empty database.

The script prints a single-line JSON payload to stdout: `{rows, chat_jid, query, truncated, rows_dropped, error}`. Each entry in `rows` carries `id`, `timestamp`, `sender_name`, `content`, `is_from_me`, `content_truncated`. Newest-first ordering. The serialized output honors the `rules/query-size-limits.md` tool-result budget on every path. `truncated` reports that the cap engaged, `content_truncated` marks a clipped row, and `rows_dropped` counts rows cut from the result (cap mechanics: see `scripts/query-message-history.py`, `cap_payload`). On a truncated result, narrow the filters or batch with `--offset` instead of treating the rows as complete. `error` is `null` on clean success and a short string on runtime failure (DB unreadable, missing env var), exit 1 with the JSON still emitted. Usage errors (bad flags: exit 2) print the diagnostic to stderr only — no JSON on stdout; do not parse stdout on exit 2. If `rows` is empty AND `error` is `null`, the search ran cleanly with no matches — proceed silently with that information; do not fabricate matches. If `error` is non-null, surface the error to the caller and stop. Otherwise return the matched rows in the format the caller needs.

For schema or compaction-incident context, read this reference, relative to this skill:

```text
references/context-recovery.md
```

Finish here.


## Step 2 — Resolve a Telegram link

```bash
skill_file="/absolute/path/to/loaded/SKILL.md"
python3 "${skill_file%/*}/scripts/resolve-telegram-link.py" "<message-id>"
```

Pass the Telegram, internal bot, or internal button-answer ID. The lookup reads only the current chat and does not change the store or Telegram. Exit 0 prints one JSON line with `{url, chat_jid, topic, preview, linked_button_card}`. A button answer links its original card. The resolver uses the host's stored public chat username when valid, or the numeric chat path otherwise. Verify the target from an authoritative message ID or the complete source message. Do not verify from the preview alone or infer a username. Exit 1 prints `{error}` to stdout and recovery guidance to stderr. Exit 2 prints usage to stderr only. Do not link anything on failure.

Finish here.
