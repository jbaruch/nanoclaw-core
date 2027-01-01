# Check-unanswered state and reader contract

`scripts/check-unanswered.py` is the sole reader/writer of
`/workspace/state/check-unanswered/seen.json`. The host mounts `/workspace/state`
per group (`jbaruch/nanoclaw`, `src/volume-mounts.ts`). The file is
`{"schema_version": 3, "chat_jid": "<native chat>", "seen": {"<message id>": "<review result>"}}`.
The file is one versioned record; `seen` entries belong to that record.
The reader accepts integer versions 1 through 3, and the writer emits version 3.
Missing or unsupported versions, malformed JSON, another chat's state, and
unknown values produce an unavailable result and leave the file intact. A
missing file means no previous results. The private directory is mode `0700`
and the state file is mode `0600`. Writes replace the file atomically.

Version 2 accepts `addressed_inline`, `unanswered`, `cant_tell`, `no_request`,
and `review_required`. The first four are v4 choices. The last marks an
evidence or classifier failure offered to Claude. Version 1 accepts the
same values because the original v4 writer emitted the two new values
under version 1, alongside the three choices used before v4.

On a successful precheck or owner-notice run the owning script restamps versions 1 and 2 as version 3,
retaining the values of candidates still in the live query. Eligible
recorded ordinary candidates are neither classified nor offered again. v4 is the
only live question. A revert PR that restores the previous question must
retain the version-aware reader and these deduplication values so deployed
state remains readable. The approved v4 routes are documented next to
`QUESTION` in `scripts/check-unanswered.py`.

## Installed Jev client

The cadence uses `jev-client.py` from the installed `jbaruch/coding-policy`
Jev skill. The trusted launcher can set `JEV_CLIENT_PATH` to its
absolute installed path. With no pin, the script searches the provider's
documented ACR adapter directories under the runtime home.
An invalid pin, missing install, or symbolic link routes the candidate to
Claude review.

Jev and evidence failures offer the candidate for Claude review and write a
sanitized diagnostic to stderr. Each run starts new requests only within
`CLASSIFY_BUDGET_SECONDS`. A candidate deferred by that budget or omitted
from stdout to fit the output bound remains unrecorded for the next run.

This is a core per-group cadence, as required by the owner's
[placement ruling](https://github.com/jbaruch/nanoclaw-core/issues/110#issuecomment-6843296921).
A single cross-group sweep would belong in admin. No group registry or other
chat's messages are read, even when a trusted group's DB mount contains them.

The existing runtime owns and initializes `messages` inline in
`jbaruch/nanoclaw`, `src/db.ts` `createSchema`; `reply_to_message_id` is added
by `addColumnIfMissing`, and the `telegram_message_id` inline upgrade backfills
inbound Telegram IDs. This reader requires message `id`, `chat_jid`,
`sender`, `sender_name`, `content`, `timestamp`, `is_from_me`, `is_bot_message`, `thread_id`,
`reply_to_message_id`, `reply_to_message_content`,
`telegram_message_id`, and, when present, `raw_text`.
The host's nullable `raw_text` column
([jbaruch/nanoclaw#1995](https://github.com/jbaruch/nanoclaw/pull/1995)) holds
the inbound Telegram text or caption as the sender typed it. A schema without
it reads as `NULL` for every row.
Host state migration 047 adds the nullable `messages.gate_verdict` column.
The inbound gate orchestrator writes its final verdict for the message's
`(chat_jid, id)`. The filtered store copies it with the current chat's messages.
Only a stored `deny` excludes a non-Main candidate. A missing column, a null
verdict or an inconclusive verdict leaves the message eligible for review.
It also reads the existing `reactions` table, initialized by `createSchema`,
requiring `message_id`, `message_chat_jid`, and `reactor_jid`. A current-chat
`bot@telegram` reaction excludes an ordinary candidate, as does a threaded bot reply.
The Main owner notice uses the owner's usual Main chat language for the heading and all explanations on scheduled checks, and the requester's language on explicit checks. It lists the oldest reviewed, still-owed inputs that fit within
the script-owned bounds, with `+N` for additional reviewed, still-owed inputs. It uses the
operator's current zone from the `current-tz` helper, then the host-provided container `TZ`. If neither is usable, it appends ` UTC`. Typed inputs show the full owner's words. Taps show the full button label and
the original card's first line. The message or card links to the original
when query-history resolves it. Each item includes the reviewed explanation
of what reply is owed. If even a single whole item cannot fit the host bound,
its timestamp, reference and explanation identify the original.
A typed input's text comes from `raw_text`. When it is `NULL`, a `content`
that starts with a quote or reply wrapper shows as ↩️, since the owner's words
can't be split from the wrapper; other `content` is used with a leading image
placeholder dropped, or shown as 🖼 when nothing follows it.

Each entry ends with an invisible fingerprint of the chat and stored input ID.
A delivered receipt is a bot message in the same chat with a Telegram message
ID and that fingerprint at the end of a line under `⏳`, `Без ответа:`, or
`No reply:`, or under a localized heading prefixed with 📨. The host stores the submitted text, including the fingerprint,
and may prefix the header with `[M] `. The matcher also accepts the previous
`Unresolved owner inputs` header and its legacy per-input receipt line. This covers
standalone cadence notices and notices threaded to explicit check requests.
The context lookup reads full messages oldest first after the input, including
same-thread messages, unthreaded results and direct replies. A `next_after`
cursor continues a bounded page in the same chat. Up to two continuation pages are read per wake across all owner IDs. A
source that cannot fit the page leaves the outcome uncertain. If the parent row
is missing, a complete stored reply quote can supply its text. The host truncates
typed quotes after 200 UTF-16 units and silently slices button-card quotes at
200, so a possibly clipped copy cannot establish the outcome.
Selection alone records no owner disposition. Version 3 adds `owner_settled`
for an explicitly confirmed settlement, `owner_deferred` for an uncertain input
to review once more after it reaches twelve hours of age, and `owner_uncertain`
for an input still unclear at or after that point. These outcomes expire with the
24-hour candidate window. The precheck reports `data.unverified_owner_count` for
still-eligible deferred or uncertain inputs outside the offered batch, including
retries that did not fit. It omits zero counts. A positive count alone leaves
`wake_agent` false. The renderer returns the current `unverified_owner_count`
alongside `notice`, including newly accepted uncertain outcomes. This total
supersedes the precheck count.

On first uncertainty, `unverified_refs` maps each input ID to its local time,
linked to the original message or button card when available. The reviewer
uses the owner's usual Main chat language for these scheduled lines too.
The existing deferred or uncertain value
records that the renderer offered the line. A retry can still establish a reply
owed or a settlement. The line carries no settlement fingerprint. The script
writes the decision before sending, so a failed send can lose that line.

An ordinary classifier choice, including a legacy
`addressed_inline`, never settles a verified owner input. Owed inputs remain
eligible until delivery receipts arrive. Only reviewed owed items count toward +N.
This uses script-delegation's precheck envelope and stateful-artifacts'
read-only legacy runtime-table contract: it never initializes or upgrades the DB.
Untrusted groups receive the host's current-chat filtered snapshot from
`src/filtered-db.ts`; this reader never substitutes a broader source. A missing
file/schema or failed query exits 1 with an unavailable payload, never a
successful empty read.

## Live Jev replay of recorded cases

The cadence and explicit checks use the deployed question and routing.
From the trusted checkout, run `scripts/replay-version.py` with one positional
argument: `live`, `unsampled`, or `sampled`. It reads the sibling
`check-unanswered.py` and writes one version JSON document to
stdout with the model, question, long-context setting, action map and any
confidence floor. The fixed-action replay format exports the live
unsampled routing as `live` or `unsampled` and the audit routing as `sampled`.
It exits 0 on success, 2 for missing or invalid arguments,
and 1 if export raises an unhandled error, with diagnostics on stderr.
The exporter makes no API calls and changes no database, state or files.
The shell redirections below create or overwrite the JSON files.

```bash
python3 skills/check-unanswered/scripts/replay-version.py unsampled > proposed-unsampled.json
python3 skills/check-unanswered/scripts/replay-version.py sampled > proposed-sampled.json
```

Use approved real paired recordings from the same observations. Each JSONL
record has an `id` and the bounded `old_state` and `new_state` objects.
Use the baseline exporter from the revision under comparison to generate its
configuration and evidence. The current exporter exposes the live
`evidence()` from `scripts/check-unanswered.py`. Build both inputs from one
read-only snapshot per comparison. Reconstructed history can include replies
that arrived after the original decision.

Live evidence uses the host's `NANOCLAW_IS_MAIN` flag and trusted
`NANOCLAW_OWNER_SENDER_ID` when supplied. Unknown chat flags stay unknown.
Replay callers can supply trusted `is_main` and `requires_trigger` values.
The evidence uses speaker labels in place of sender IDs and resolves the
candidate's parent within the same chat. Its `complete` flag covers that link,
message text and budget clipping within the selected window.

Use `sampled(chat, message_id)` to partition recordings by native chat and
message ID. If evidence construction raises `ValueError`, record the case
for Claude review along with invalid or unavailable Jev answers. Replay
itself never invokes Claude.

Run the provider-owned `jev-replay.py` from coding-policy v0.10.131 or later with the host-configured Jev gateway.
Pass the two version JSON files via `--old` and `--new` and the paired
recordings via `--cases`. It sends two live TypeSafe requests per case, one
per version, transmitting the recorded evidence and consuming API calls.
It makes no local state changes.

```bash
JEV_ENDPOINT="${JEV_ENDPOINT:?Jev gateway required}" python3 "${jev_skill_dir}/jev-replay.py" --old baseline.json --new proposed-unsampled.json --cases unsampled.jsonl
JEV_ENDPOINT="${JEV_ENDPOINT:?Jev gateway required}" python3 "${jev_skill_dir}/jev-replay.py" --old baseline.json --new proposed-sampled.json --cases sampled.jsonl
```

The JSON report on stdout contains `cases`, `compared`, `flips` and
`unavailable`. The provider reports `low_confidence` for proposed unsure
handoffs to Claude. Exit 0 means every case was compared. Exit 1 returns an
incomplete report and an unavailable-answer diagnostic on stderr. Exit 2
reports input errors on stderr without a JSON report. Before changing production, record both
successful comparisons, review every flip, and obtain standing approval for
the proposed question, model, and routes.
