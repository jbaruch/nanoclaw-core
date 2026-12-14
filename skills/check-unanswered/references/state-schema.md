# Check-unanswered state and reader contract

`scripts/check-unanswered.py` is the sole reader/writer of
`/workspace/state/check-unanswered/seen.json`. The host mounts `/workspace/state`
per group (`jbaruch/nanoclaw`, `src/volume-mounts.ts`). The script writes schema version 3 with a native `chat_jid` and a `seen`
object keyed by message ID. Each entry carries these fields.

| Field | Meaning |
| --- | --- |
| `label` | Validated Jev Choice or a fixed fallback reason |
| `question_version` | The question contract that produced the label, using the pinned model in the script |
| `pending` | The candidate is still eligible to be offered to Claude |
| `review` | Null for unsampled candidates, `pending` for an outstanding sample, or Claude's recorded Choice label |
| `review_until` | ISO timestamp for expiration of a sampled record, null for other entries |
| `last_offered` | Positive sequence number for the sample's most recent offer, omitted until its first offer |

The script alone migrates version 1 and 2 state. It retains prior Claude
handoffs. Live candidates with legacy ambiguous labels or silence decisions
that predate the confidence gate are eligible for reclassification. Existing
pending routes and sampled reviews are preserved. Version 2 samples enter
the queue without an offer sequence. See `QUESTION_VERSION`
and `load_seen` in the precheck script.
Invalid state, unsupported versions, or another chat's state exit 1 without
rewriting the file. A missing file means no previous results.

The directory is private (mode `0700`). Atomic replacements keep the state
file at mode `0600`. The precheck and review receipt command share an
exclusive `seen.lock` file. A sweep returns an unavailable result if the lock
is busy. Review receipts retry the lock within `RECEIPT_LOCK_WAIT_SECONDS`.

Every evaluated candidate records one label. Only `no_request` and unsampled
`addressed_inline` that pass `MIN_SILENT_CONFIDENCE` stay silent. `unanswered` and
`cant_tell` go to Claude once, as do the fallback reasons `jev_low_confidence`
(a missing or below-threshold score on a verdict that could stay silent),
`jev_invalid`, `jev_unavailable`, and `evidence_out_of_bounds`. Diagnostics
omit provider bodies and message text. Time-budget deferrals haven't received
a verdict yet.
A verdict deferred by the output bound stays pending without another Jev call.
Required Claude handoffs have priority over sampled reviews in the output.

The precheck selects a deterministic sample of confident
`addressed_inline` verdicts using `ADDRESSED_INLINE_SAMPLE_PERCENT`. A sampled candidate can be reoffered
while it remains live and its review is pending. The sweep uses the space
remaining after required handoffs, offering unoffered samples first and
then rotating retries by their last offer. The receipt command accepts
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

Run the operator replay from the checkout with the installed
coding-policy Jev skill (see its [Replay and Audit contract](https://github.com/jbaruch/coding-policy/blob/v0.10.91/skills/jev/references/question-quality.md#replay-and-audit)).
Use a trusted absolute path to that skill directory.

```bash
python3 skills/check-unanswered/scripts/replay-jev.py --version previous > old.json
python3 skills/check-unanswered/scripts/replay-jev.py --version current > new.json
python3 "${jev_skill_dir}/jev-replay.py" --old old.json --new new.json --cases recorded-cases.jsonl
```

Each case has an `id` and paired `old_state` and `new_state` objects for the
same observation. Use approved recordings that contain both bounded snapshots.
The previous version is PR 165's base `34ccba7`. Its state includes the
assistant, candidate, following messages, and completeness flag. The base
question offers three choices and wakes Claude only for `unanswered`.
The provider replay calls TypeSafe without running the cadence or sending
messages. Exit 0 means every case was compared. Exit 1 reports unavailable
answers, and exit 2 reports an input error. Resolve incomplete comparisons
before rollout and review every reported flip.

The provider reports `low_confidence` for any choice below the floor. This
means Claude review for silence choices. Choices already routed to Claude
still go to Claude. For a confident `addressed_inline` result, apply
the precheck's `sampled(chat, message_id)` to the recording's chat and native
message ID. The current export's `sampled_inline_review` action surfaces these
cases even when the choice is unchanged. Record a Claude handoff when
`sampled` returns true and silence when it returns false. Keep the native
identifiers available locally for this review, keyed by the replay case ID.
