# Core ACR changelog

## 0.1.201

- Bring ACR up to date with the parallel test suite from #182 and publish both channels together on an explicit version increase.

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
