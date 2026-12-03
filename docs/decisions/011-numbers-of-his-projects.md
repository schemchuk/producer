# 011 — Numbers of his projects come from each project's own stats export

Status: proposed 2026-12-03 (with `docs/03-tasks.md`, waiting for his "так")
## Context
Since 2026-12-03 Hivewood and the beekeeper factory are the team's training ground for video
quality (spec F9). Quality needs the audience retention curve and watch-to-the-end of each
video, which only YouTube Analytics gives, and only to the channel owner. ADR 006 takes own
channels' numbers from postpilot's stats store, but postpilot holds no YouTube Analytics:
its YouTube token has the upload scope only. Hivewood already reads YouTube Analytics with
a read-only owner token (its H7, T18), and the director's T11 already plans to read
"Hivewood's stats files".
## Decision
Each of his projects exports its own numbers as files in one shared, versioned contract
`stats/v1` (one JSON file per video: ids, totals, the retention curve and the video's
timeline of beats and shots by id, never the lines themselves). The export is a task in that
project, done by its own gates through a PR. The producer and the director both read the
same files, paths listed in the producer's `config/projects.toml`. Tokens stay in the
project that owns them.
## Why
One reader of the platform per channel, no secrets copied between projects, one format for
two readers (the brain's rule: a shared need is built once).
## Alternatives
Producer reads YouTube Analytics itself: copies the owner's token into a second project.
Through postpilot: needs a new scope and an Analytics client there for a need postpilot does
not have.
## Consequences
Hivewood gets a small export task; the beekeeper factory gets the same export plus an owner
token for its channel (his step, when that task starts). Own channels later use the same
contract, written by each channel's repo. ADR 005 still holds for findings; the producer may
now also change the director's repo by its gates (his word, 2026-12-03).
