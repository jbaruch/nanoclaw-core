# Verification Context

LLMs synthesize plausible answers from prior context, which can produce
confident wrong reports. Memory of what should be installed is not evidence
of what is installed. Recalled file paths, task state, deploy freezes and config
flags can all go stale.

Tool-call success means the tool ran; it does not establish that the outcome
matches the intent.

## Task-owned tab disposal

1. Verify the exact recorded target belongs to the current task. Do not
   close shared tabs or tabs needed for a handoff.
2. Use an existing authorized authoritative post-close read when available.
   In agent-browser 0.39.2, a normal close response and omission from a
   session-local or filtered list are not proof of closure.
3. With no authoritative read, attempt exact-ID disposal once. Keep the
   outcome unverified in internal diagnostics. Report it if it needs the
   owner's attention or they asked about cleanup. Do not retry the completed
   source task over unresolved cleanup.

Verify every other action and any claimed outcome independently.
