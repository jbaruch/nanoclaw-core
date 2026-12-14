# Check-unanswered state and reader contract

`scripts/check-unanswered.py` is the sole reader/writer of
`/workspace/state/check-unanswered/seen.json`. The host mounts `/workspace/state`
per group (`jbaruch/nanoclaw`, `src/volume-mounts.ts`). The script writes schema version 4 with a native `chat_jid` and a `seen`
object keyed by message ID. Each record contains a `label` (Jev choice or
fallback reason) and a boolean `pending` (still queued for Claude).
The script upgrades deployed v1 state by retaining `unanswered` handoffs
and reconsidering legacy `addressed_inline` and `cant_tell` silence.
The intermediate PR schemas v2 and v3 were never deployed. Invalid state,
unsupported versions, or another chat's state exit 1 without rewriting the
file. A missing file means no previous results.

The directory is private (mode `0700`). Atomic replacements keep the state
file at mode `0600`. The sweep uses an exclusive `seen.lock` file and returns
an unavailable result if another sweep owns it.

Only confident `no_request` and unsampled confident `addressed_inline`
stay silent. Claude receives all other choices and the fallback reasons
`jev_low_confidence`, `jev_invalid`, `jev_unavailable`, and
`evidence_out_of_bounds`. Sampling uses the deterministic
`sampled(chat, message_id)` predicate on confident `addressed_inline` verdicts.

The precheck emits IDs and reasons in candidate order within one output
bound. Overflow stays pending until a later sweep without another Jev call.
An emitted handoff is consumed even if Claude's turn is interrupted.
Records expire when the candidate leaves the live query.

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

The candidate and following turns share the long-context request budget
(`MAX_JEV_REQUEST_BYTES`), including the question and JSON envelope. Preceding
turns provide optional context and can be clipped or omitted. A false
`complete` flag means some evidence was missing or clipped. Missing reply metadata on an ordinary
unthreaded message is valid.

The precheck uses coding-policy's installed `jev-client.py` with long context.
A trusted host launcher can set `NANOCLAW_JEV_CLIENT` to the absolute installed
client path. Otherwise the precheck checks the documented ACR directories and
then the Tessl plugin directory under the host user's home. The same precheck
can run in worker checkouts, so lookup always skips the project tree. Missing
or unusable installations route to Claude as `jev_unavailable`.

Run the operator replay using the installed coding-policy Jev skill's
[unmodified replay tool](https://github.com/jbaruch/coding-policy/blob/v0.10.91/skills/jev/references/question-quality.md#replay-and-audit).

```bash
python3 "${jev_skill_dir}/jev-replay.py" --old base.json --new current-unsampled.json --cases unsampled.jsonl
python3 "${jev_skill_dir}/jev-replay.py" --old base.json --new current-sampled.json --cases sampled.jsonl
```

Extract the exact `MODEL` and `QUESTION` from the base
(`34ccba705e8304a0343e014f882047230d7c70a4`) and current precheck for their
version documents' `model` and `question` fields. The base action map sends
`unanswered` to `claude` and sends `addressed_inline` and `cant_tell` to
`silent`. Both current documents set `min_confidence` to 0.70, map
`no_request` to `silent`, and map `unanswered` and `cant_tell` to `claude`.
Map `addressed_inline` to `claude` in the sampled document and `silent` in
the unsampled document. Interpret the replay tool's `low_confidence` route
as `claude`.

Use approved real paired recordings whose requests fit standard context,
where the long-context header has equivalent behavior. Each JSONL case
carries an `id` and the exact bounded `old_state` and `new_state` for the
same observation. Partition the cases by applying `sampled(chat, message_id)`
to each recording's native chat and message ID. Larger pairs require a
provider replay tool that supports long context.

Exit 0 means every case was compared, exit 1 reports unavailable answers,
and exit 2 reports input errors. Complete both comparisons and review every
reported flip before rollout.
