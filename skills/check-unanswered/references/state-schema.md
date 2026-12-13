# Check-unanswered state and reader contract

`scripts/check-unanswered.py` is the sole reader/writer of
`/workspace/state/check-unanswered/seen.json`. The host mounts `/workspace/state`
per group (`jbaruch/nanoclaw`, `src/volume-mounts.ts`). The script writes schema version 2 with a native `chat_jid` and a `seen`
object keyed by message ID. Each entry carries these fields.

| Field | Meaning |
| --- | --- |
| `label` | Validated Jev Choice or a fixed fallback reason |
| `question_version` | The question contract that produced the label, using the pinned model in the script |
| `pending` | The candidate is still eligible to be offered to Claude |
| `review` | Null for unsampled candidates, `pending` for an outstanding sample, or Claude's recorded Choice label |
| `review_until` | ISO timestamp for expiration of a sampled record, null for other entries |

The script alone migrates version 1 records. It keeps definitive old verdicts
and reclassifies live legacy `cant_tell` candidates under the current question.
The legacy label combined two meanings. Existing records in schema version 2
retain their labels, pending routes, and reviews. See `QUESTION_VERSION` and
`load_seen` in the precheck script.
Invalid state, unsupported versions, or another chat's state exit 1 without
rewriting the file. A missing file means no previous results.

The directory is private (mode `0700`). Atomic replacements keep the state
file at mode `0600`. The precheck and review receipt command share an
exclusive `seen.lock` file. A busy writer returns an unavailable result.

Every evaluated candidate records one label. Only `no_request` and unsampled
`addressed_inline` at confidence 0.70 or higher stay silent. `unanswered` and
`cant_tell` go to Claude once, as do the fallback reasons `jev_low_confidence`
(a missing or below-threshold score on a verdict that could stay silent),
`jev_invalid`, `jev_unavailable`, and `evidence_out_of_bounds`. Diagnostics
omit provider bodies and message text. Time-budget deferrals haven't received
a verdict yet.
A verdict deferred by the output bound stays pending without another Jev call.

The precheck selects a deterministic 5% sample of confident
`addressed_inline` verdicts. A sampled candidate can be reoffered
while it remains live and its review is pending. The receipt command accepts
a matching known sample in the current chat, and identical receipts are
idempotent. The skill submits an `unanswered` receipt only after the send
confirms delivery and leaves the review pending if delivery is unconfirmed. Records contain labels and comparison outcomes along with the
message ID and routing metadata. A sample remains available through its
`review_until` deadline even if the candidate leaves the live query. See
`REVIEW_RETENTION` in the precheck script. Other records expire when the
candidate leaves the query.

This is a core per-group cadence, as required by the owner's
[placement ruling](https://github.com/jbaruch/nanoclaw-core/issues/110#issuecomment-6843296921).
A single cross-group sweep would belong in admin. No group registry or other
chat's messages are read, even when a trusted group's DB mount contains them.

The existing runtime owns and initializes `messages` inline in
`jbaruch/nanoclaw`, `src/db.ts` `createSchema`; `reply_to_message_id` is added
by `addColumnIfMissing`, and the `telegram_message_id` inline upgrade backfills
inbound Telegram IDs. This reader requires message `id`, `chat_jid`,
`sender_name`, `content`, `timestamp`, `is_from_me`, `is_bot_message`,
`reply_to_message_id`, and `telegram_message_id`.
It also reads the existing `reactions` table, initialized by `createSchema`,
requiring `message_id`, `message_chat_jid`, and `reactor_jid`. A current-chat
`bot@telegram` reaction excludes a candidate, as does a threaded bot reply.
This uses script-delegation's precheck envelope and stateful-artifacts'
read-only legacy runtime-table contract: it never initializes or upgrades the DB.
Untrusted groups receive the host's current-chat filtered snapshot from
`src/filtered-db.ts`; this reader never substitutes a broader source. A missing
file/schema or failed query exits 1 with an unavailable payload, never a
successful empty read.


## Jev evidence and operator replay

Jev receives the assistant name, candidate, surrounding messages, and a
`complete` flag. Each turn carries the native ID, Telegram ID, reply-to ID,
sender name, text, timestamp, and host-derived bot flag. All rows come from
the current chat. The host message rows carry conversation evidence. Mentions
of skills or tools are participant text.

See `evidence`, `MAX_PRECEDING`, `MAX_CONTEXT`, and `MAX_STATE_BYTES` in
the precheck script for input bounds. A false `complete` flag means some
evidence was missing or clipped. Missing reply metadata on an ordinary
unthreaded message is valid.

Run the operator replay from the checkout:

```bash
python3 skills/check-unanswered/scripts/replay-jev.py recorded-cases.jsonl
```

Each input line is an object with `old_state` and `new_state` holding the
previous and current bounded Jev state objects for the same case and
observation time. A previous-state record alone lacks the added context.
Use approved recordings with both snapshots. Replay sends both to TypeSafe
through the same OneCLI route used by the precheck. It reads only the input
file and does not run the cadence, change seen-state, send messages, or wake
Claude.

Each output line includes the 1-based input `line`, `old` and `new` objects
with `verdict` and `confidence`, and `flipped`. A missing provider confidence
is JSON null. A failed verdict reports its fallback reason with null
confidence and null `flipped`. Exit 0 means all comparisons succeeded.
Exit 1 means at least one input line or comparison failed, or the file
could not be read. Malformed lines receive a diagnostic on stderr.
