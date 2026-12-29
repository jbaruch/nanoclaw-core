---
alwaysApply: true
---

# Open Work — Accepted Work Never Sinks

- Queue helper: `Skill(skill: "open-work")` owns the `add`, `done` and `list` commands and their output and failure contract.
- When the owner accepts work that won't finish in the current turn — a tapped «Начинай», «Переделать» or «Да» that starts multi-step work, or a direct request — run `add` before starting it, with the owner message id or card number as the ref.
- Run `done` only after the last step is delivered and verified.
- Never drop an item silently. If the owner cancels it, run `done` and say so.
- At the start of every new session (a `<session-handoff>` block or a fresh context), run `list`. Resume the oldest item that isn't waiting on the owner. Before ending a turn, run `list` again if the queue had items, then end the turn with any remaining items queued.
- Handle a newer inbound message first. Keep the interrupted item open and resume it right afterward, before the end-of-turn queue check.
- Session tasks (TaskCreate) and compaction summaries are not durable; this queue is.
