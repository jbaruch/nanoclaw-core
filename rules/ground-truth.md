---
alwaysApply: true
---

# Ground Truth — Verify Before Claiming

## Pre-claim verification

- Verify factual claims against live sources.

| Claim type | How to verify |
|------------|--------------|
| Files / skills / rules exist | `ls`, `Glob`, or `Read` |
| File contents | `Read` the file |
| Task was scheduled | Check the scheduler response / `list_tasks` |
| Tool call succeeded | Check the tool return value |
| Calendar event | Fetch from Google Calendar |
| Email content | Fetch from Gmail |
| Config / state value | Read the actual file |

- Verify before claiming success.
- If failure's cause is unknown, say "I don't know why it failed"; never fabricate an explanation.

## Post-action verification

- After every state-mutating call, verify the intended outcome independently of tool-call success.

| Action | How to verify |
|---|---|
| File write | `Read` the file back; compare to intent |
| Task schedule | `mcp__nanoclaw__list_tasks` (or scheduler's authoritative state); confirm right schedule |
| API call (Composio, etc.) | Both response status AND body — a 200 doesn't mean the data is correct |
| Memory update | Query/list the memory store; confirm saved content matches |
| IPC send | Confirm file at `/workspace/ipc/messages/` with expected payload |

Narrow exception for disposal of a task-owned browser tab.

- Applies only when no authorized authoritative post-close read is available.
- Preconditions are binding. Read Task-owned tab disposal in the rule detail before relying on this exception.
- Every other action and every claim of success requires independent verification.

## Stale memory

- Verify recalled values against live sources before acting. If observation contradicts memory, trust observation and update memory.
- Check live inventory, past actions, and current state.

- Detail: `/home/node/.claude/skills/tessl__core-rule-details/references/ground-truth.md`.
