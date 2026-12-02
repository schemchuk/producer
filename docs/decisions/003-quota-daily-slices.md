# 003 — The API quota is spent in daily slices with a cache

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
YouTube Data API: 10 000 free units a day; `search.list` costs 100, `channels.list` and
`videos.list` cost 1 per call (up to 50 ids).
## Decision
The weekly scan is split into 7 daily slices of at most 8 000 units; 2 000 a day stay for
own channels and retries. Every answer is cached in SQLite; a channel is refetched only after
its refresh window. A counter stops the run before the limit.
## Why
About seven times the coverage of one weekly burst, and never over quota.
## Alternatives
One weekly burst: a seventh of the coverage. A quota increase: free but needs a Google audit;
can be added later on top of this.
## Consequences
A full market picture takes a week; cards say the date of their data.
