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
as question version 1 and reclassifies live legacy `cant_tell` candidates
under version 2. The legacy label combined two meanings.
Invalid state, unsupported versions, or another chat's state exit 1 without
rewriting the file. A missing file means no previous results.

The directory is private (mode `0700`). Atomic replacements keep the state
file at mode `0600`. The precheck and review receipt command share an
exclusive `seen.lock` file. A busy writer returns an unavailable result.

Every evaluated candidate records one label. `no_request` and unsampled
`addressed_inline` stay silent. `unanswered`, `cant_tell`, `jev_invalid`,
`jev_unavailable`, and `evidence_out_of_bounds` go to Claude once. These
fallbacks cover malformed responses, provider or transport failures, and
evidence that cannot fit the input bound. Diagnostics omit provider bodies
and message text. Time-budget deferrals haven't received a verdict yet.
A verdict deferred by the output bound stays pending without another Jev call.

The precheck selects a deterministic sample of `addressed_inline` labels
with the named setting in the script. A sampled candidate can be reoffered
while it remains live and its review is pending. The receipt command accepts
a matching known sample in the current chat, and identical receipts are
idempotent. Records contain labels and comparison outcomes along with the
message ID and routing metadata. Sample records remain available for seven
days even if a candidate leaves the live query. Other records expire when
the candidate leaves the query.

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
