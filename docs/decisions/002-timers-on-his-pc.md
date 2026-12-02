# 002 — Runs on systemd user timers on his PC

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
Scans and learning must run without him, free, within the Claude subscription.
## Decision
systemd user timers with `Persistent=true`: scan daily (one slice), learn weekly.
## Why
`claude -p` runs on the subscription only on his machine; a missed run catches up at boot.
## Alternatives
GitHub Actions cron: needs a paid API key for Claude. Manual runs only: against autonomy.
## Consequences
No runs while the PC is off; the bot reports a run that was late or failed.
