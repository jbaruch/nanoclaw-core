# Core ACR changelog

## 0.1.210 — 2027-01-01

- Ask the gateway for `jev` when checking unanswered messages and wake the agent on failure.

## 0.1.209 — 2026-12-30

- Refresh both Coding Policy publisher pins to 425b337.

## 0.1.208 — 2026-12-30

- ci(publish): gate publication on ACR skill lint

## 0.1.206 — 2026-12-29

- Refresh both Coding Policy publisher pins to v0.10.144. Match its ACR source pin.

## 0.1.205 — 2026-12-29

- fix(check-unanswered): explain outstanding Main replies and flag each unverified message once
- Leave suspected Main owner inputs to the default session and distinguish pre-exit queue checks from starting accepted work.

## 0.1.204 — 2026-12-29

- Publish ACR and Tessl at the reviewed version after checking both manifests in PRs (#183).

## 0.1.202 — 2026-12-29

- fix(current-tz): clarify when a local time can be compared

## 0.1.199

- Correct the host migration for `messages.gate_verdict` to 047 in the check-unanswered schema reference.

## 0.1.197

- Match Tessl’s reply detection, replay behavior, and rules for scheduled tasks that skip SOUL.md.

## 0.1.183 — 2026-12-13

- Add offline replay inputs for the proposed check-unanswered classifier. Keep the deployed cadence behavior.

## 0.1.182

- Close Host-opened task tabs through `close_task_browser_tab` and accept its verified `{"closed":true}` result.
- For authorized non-Host tabs, accept a matching JSON close receipt from the pinned agent-browser 0.39.2 build as proof of task-owned tab absence.

## 0.1.181 — 2026-12-07

- Publish Core to ACR on reviewed manifest version bumps without changing Tessl publication.
