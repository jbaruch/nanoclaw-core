# Core ACR changelog

## 0.1.183 — 2026-12-13

- Route uncertain Jev verdicts and errors to Claude. Keep only confident non-requests and unsampled confident inline answers silent.
- Record a sampled dropped request as reviewed after its reply is delivered. Add bounded reply context and a dry-run Jev comparison script.

## 0.1.182

- Close Host-opened task tabs through `close_task_browser_tab` and accept its verified `{"closed":true}` result.
- For authorized non-Host tabs, accept a matching JSON close receipt from the pinned agent-browser 0.39.2 build as proof of task-owned tab absence.

## 0.1.181 — 2026-12-07

- Publish Core to ACR on reviewed manifest version bumps without changing Tessl publication.
