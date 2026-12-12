# Verification Context

LLMs synthesize plausible answers from prior context, which can produce
confident wrong reports. Memory of what should be installed is not evidence
of what is installed. Recalled file paths, task state, deploy freezes and config
flags can all go stale.

Tool-call success means the tool ran; it does not establish that the outcome
matches the intent.

## Task-owned tab disposal

Before closing, verify ownership and find exactly one fresh `tab list --json`
row with the recorded `targetId` in the same pinned session. Leave shared or
uncertain targets and tabs needed for handoff untouched. A recorded initial
blank must still be `about:blank`.

### Host-opened tabs

Call `close_task_browser_tab` once with the exact recorded `targetId`. A
successful Host result of `{"closed":true}` is proof that the Host verified that
exact requested target absent. If the tool is unavailable, refuses, fails, or
returns an unknown or unverified outcome, record cleanup as unverified.
Never retry or fall back to `agent-browser tab close`.

### Independently authorized non-Host tabs

Run `agent-browser --json tab close <tabId>` once in the same pinned session
using the verified row's `tN`. Require a successful command exit and JSON
`success: true`, with `data.closed: true` and `data.closeReceipt` containing
numeric `version: 1` and `kind: "browser-wide-target-absence"`. Both
`data.targetId` and `data.closeReceipt.targetId` must exactly match the recorded
target ID. The agent-browser 0.39.2 producer with the pinned
`agent-browser-0.39.2-pinned-bootstrap.patch` emits this receipt after an
affirmative close acknowledgement and a well-formed browser-wide inventory
from the same connection shows the exact target absent. Verify ownership
before relying on the receipt for absence.

A bare `closed: true` from the CLI, a text acknowledgement, a close error
(including `outcome unverified`), a session-local or filtered list omission, or
a missing, malformed, unsupported, or mismatched receipt leaves closure
unverified. Do not retry or issue another close to obtain proof.

### Cleanup reporting

For either route, if cleanup is skipped or unverified, record the exact target
ID and a safe reason internally. Report it if the owner needs to act or asked
about cleanup. Cleanup does not change source coverage, cursor advancement,
or settlement. Do not rerun the source task to verify cleanup.

The 2026-12-12 live deployment test for
[NanoClaw #1932](https://github.com/jbaruch/nanoclaw/issues/1932) used
`nanoclaw-agent:e51f0dfd…` with this patch. CDP `/json/list` confirmed the
scratch target was absent after closing. The pinned producer reads
`Target.getTargets` up to twice after `Target.closeTarget` and returns
`outcome unverified` if readback cannot establish absence.

Verify every other action and any claimed outcome independently.
