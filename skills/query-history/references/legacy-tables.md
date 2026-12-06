# Read-only legacy runtime tables contract

The finite table inventory is `messages`, `chats` and `registered_groups` in
the host's shared `messages.db` (container default:
`/workspace/store/messages.db`). The owner and schema of record are
[`jbaruch/nanoclaw`, `src/db.ts:createSchema`](https://github.com/jbaruch/nanoclaw/blob/main/src/db.ts).
That function initializes the tables and performs inline upgrades, including
adding legacy message flags and chat metadata. This contract makes no
migration-version or per-record schema-version guarantee.

## Readers and required fields

| Reader | Table | Required fields and use |
| --- | --- | --- |
| `skills/query-history/scripts/query-message-history.py` | `messages` | `chat_jid` scopes to `NANOCLAW_CHAT_JID`; `id` and `timestamp` order results; `id`, `timestamp`, `sender_name`, `content`, `is_from_me` are returned. Keyword filters use `content`; sender filters use `sender_name`. |
| `skills/query-history/scripts/resolve-telegram-link.py` | `messages` | `chat_jid`, `id`, `telegram_message_id`, `reply_to_message_id`, `thread_id`, `content`. Resolve one message within the current chat. A button answer uses its parent card's verified platform ID in that chat. |
| `skills/query-history/scripts/resolve-telegram-link.py` | `chats` (optional) | `jid` matches `NANOCLAW_CHAT_JID`; `username` supplies the public link prefix only when valid. |
| Default-silence's registration check (`rules/default-silence.md`) | `registered_groups` | `jid` identifies the current chat; `requires_trigger` selects triggered (`1`) or untriggered (`0`) mode. |

`sender_name` stores `Display (@username)`; `is_from_me = 1` marks the bot's
own messages. This contract does not require unrelated tables or columns.

The host initializer creates `chats.jid` as the primary key. The host's
`state-030-chats-username` migration adds nullable TEXT `chats.username`.
The Telegram adapter supplies the username from the platform chat object
only for non-private chats. The host's `storeChatMetadata` replaces it on
metadata updates that carry a username and clears it when Telegram reports
none. Updates without that metadata leave the last observed value unchanged.
The filtered history snapshot exposes only the current chat's row.

The resolver accepts only usernames matching `[A-Za-z][A-Za-z0-9_]{3,31}`.
A missing table, older schema without the username column, absent row, NULL,
or invalid value uses the verified numeric supergroup ID instead. The resolver
does not infer a username from the title or refresh metadata with Telegram.
Other query failures still fail the lookup.

## Read and refusal behavior

Readers only query the authorized host database for the current chat. The
history helper opens it with SQLite `mode=ro`; `NANOCLAW_DB` can identify its
mounted path. Registration uses `registered_groups`, not the derivative,
incomplete `/workspace/ipc/available_groups.json`.

Readers never initialize, migrate, backfill or substitute a database. Missing
required tables or columns, or any query failure, mean the read is unavailable,
never a successful empty search or an unregistered/default-triggered chat.
The history helper exits non-zero with an error payload and actionable stderr;
the registration check reports unavailable and stops rather than guessing a
mode. Check the host DB mount/path and ask the host runtime owner to restore
the required schema; readers do not repair it. A successful query with no
matching rows is distinct from a query failure.
