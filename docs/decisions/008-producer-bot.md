# 008 — Its own Telegram bot "продюсер"

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
F13: short messages, reports, proposals with "так / ні", voice answers.
## Decision
A new bot on his machine (systemd user service, long polling), built on the brain package's
Telegram client and voice transcription. Owner only. A proposal stays open 7 days; silence
means "ні".
## Why
Project bots stay about their projects (as with the director); the producer stays
independent of the brain's bot.
## Alternatives
Shared with the director: mixed messages, one token for two projects. The brain bot: ties
the producer to the brain.
## Consequences
One @BotFather step for him; token into `.env`.
