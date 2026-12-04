# 014 — Title, description and cover of a published video change through postpilot

Status: proposed 2026-12-04 (waits for his "так" with track D of `docs/03-tasks.md`)
## Context
Packaging is a main growth lever, and it matters most for videos already out. Postpilot
holds the publishing tokens and only uploads (YouTube `youtube.upload` scope); nothing can
change a published video's title, description or cover yet. ADR 006 and 011 keep tokens in
the project that owns them.
## Decision
Postpilot gains an edit path by its own gates: a project repo publishes an `edit/<video>-<n>`
release (manifest: video id, new title and / or description, optional `cover.png`), and
postpilot's existing release scan applies it with `videos.update` / `thumbnails.set`,
keeping the AI label and its own checks, and reports the result. The new words come from
the project's own writer job (brain is law); the producer only orders the edit with a brief.
The scope `youtube.force-ssl` for the two channels is his step.
## Why
Same contract shape postpilot already reads (`reel/`, `post/`), no token leaves postpilot,
every edit is a visible release that can be reversed by a second edit.
## Alternatives
The producer calls the YouTube API itself: copies write tokens. Edits by hand in Studio: he
would do routine work, against F10.
## Consequences
A postpilot task and ADR there; his consent for the wider scope; each edit is logged and
undone like any other action (ADR 013).
