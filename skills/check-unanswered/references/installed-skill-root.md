# Installed Skill Root

Use the absolute path of the active skill's `SKILL.md` from the harness's
skill metadata or from the file you opened to load this skill. In each
command, replace `/absolute/path/to/loaded/SKILL.md` with that path, quoted
for the shell. The command removes the filename and opens the co-shipped
helper in the adjacent `scripts/` directory.

If the loaded file's path is unknown, get it from the active skill entry
and open that file before running the helper. If you cannot identify it,
stop. Do not guess from the working directory, assume an adapter-specific
install location, or substitute a different copy of the skill.

## Precheck sibling helpers

`scripts/check-unanswered.py` resolves siblings from the parent of its own
skill directory. The source and unprefixed install use `check-unanswered`,
`current-tz`, and `query-history`. The host-rendered install uses
`tessl__check-unanswered`, `tessl__current-tz`, and `tessl__query-history`.
The precheck removes the `check-unanswered` suffix from its directory name
and prepends that same prefix to each sibling name.

- `current-tz/scripts/read-current-tz.py` takes no arguments and reads the
  fixed host store at `/workspace/store/messages.db`. On exit 0 its JSON
  reports `available`, `tz`, `local_now`, and `local_date`. The precheck uses
  the reported `tz` when available and uses the container `TZ` or UTC when
  no usable zone is returned.
- `query-history/scripts/resolve-telegram-link.py` takes the message ID and
  the current `NANOCLAW_CHAT_JID`. On exit 0 its JSON provides `url`,
  `chat_jid`, `topic`, `preview`, and `linked_button_card`. The precheck uses
  the URL when the chat and button-card status match the entry. A failed
  lookup yields a plain-text excerpt.
