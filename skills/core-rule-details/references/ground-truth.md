# Verification Context

LLMs synthesize plausible answers from prior context, which can produce
confident wrong reports. Memory of what should be installed is not evidence
of what is installed. Recalled file paths, task state, deploy freezes and config
flags can all go stale.

Tool-call success means the tool ran; it does not establish that the outcome
matches the intent.

## Task-owned tab disposal

1. Before closing, verify that the exact recorded target belongs to the current
   task in the same pinned session. Leave shared or uncertain targets and tabs
   needed for handoff untouched. A recorded initial blank must still be
   `about:blank`.
2. Close that exact target once. Verify closure with an existing authorized
   authoritative post-close read or a successful native JSON close result with
   `closed: true` and a `closeReceipt` containing numeric `version: 1`,
   `kind: "browser-wide-target-absence"`, and a `targetId` that exactly matches
   both the requested target ID and the result's `targetId`. The producer emits
   this receipt only after an affirmative close acknowledgement and a
   well-formed browser-wide inventory from the same connection shows the exact
   target is absent. The receipt proves absence, not ownership.
3. A legacy acknowledgement, including bare `closed: true`, or omission from
   a session-local or filtered list is not proof. A missing, malformed,
   unsupported, or mismatched receipt is not proof either. If no authoritative
   read establishes absence and there is no qualifying receipt, record the
   exact target ID and a safe reason internally as unverified. Report it if the
   owner needs to act or asked about cleanup. Do not repeat the close or rerun
   the source task to verify cleanup. Cleanup does not change source coverage,
   cursor advancement, or settlement.

Verify every other action and any claimed outcome independently.
