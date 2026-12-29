---
name: current-tz
description: Read the operator's current IANA timezone from the host-owned `tz_state` singleton. Use when a skill needs the zone the operator is in right now — phrasing "today" / "tomorrow", picking the parse zone for a "remind me at 8am" reminder, deciding whether a local time has passed — instead of the container clock, `home_tz`, or a hand-written SQL read.
---

# current-tz Skill

Process steps in order. Do not skip ahead.

This skill is the single shared reader for the operator's current zone.

For helper lookup, use the [installed skill root contract](references/installed-skill-root.md).

## Step 1 — Read the operator's current zone

```bash
skill_file="/absolute/path/to/loaded/SKILL.md"
python3 "${skill_file%/*}/scripts/read-current-tz.py"
```

Stdout follows the Scoped current-zone script contract in `rules/temporal-awareness.md`; `local_now` is ISO-8601 with offset, `local_date` is `YYYY-MM-DD` and the diagnostic is on stderr.

Exit codes: `0` — the store was read and `available` is the answer. `1` — the store could not be read (missing file, no `tz_state` table, corruption, permission); stdout still carries the unavailable shape. On exit `2`, report the usage error and stop. For exits `0` and `1`, proceed immediately to Step 2.

## Step 2 — Act on the result

- `available: true` → use `local_now` and `local_date` as the operator's wall clock and date.
- `available: true` → pass `tz` to any script that converts another instant.
- `available: false` on exit `0`, phrasing surface → fall back to explicit dates, no relative words and no warning marker.
- `available: false` on exit `0`, scheduling caller that must pick a zone → use the container `$TZ`.
- Exit `1`, scheduling caller → treat it as a hard failure and surface the stderr diagnostic.
- Exit `1`, phrasing surface → degrade as for `available: false`.
- For a local-time comparison on exit `0` or `1`, report the result as unknown if the zone is unavailable and the time lacks an explicit offset. Otherwise resolve the instant and call `Skill(skill: "now-vs-deadline")`.
- Never read `home_tz` as a stand-in for where the operator is.

For proactive timing examples or contract background, read this reference, relative to this skill:

```text
references/temporal-awareness.md
```

Finish here.
