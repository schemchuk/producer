# Contracts

| File | Owner | Copied from |
|---|---|---|
| `stats.v1.json` | the producer (ADR 011) | (this repo) |
| `stats.v1.1.json` | the producer (T20, ADR 013) | (this repo) |
| `stats.v1.2.json` | the producer (T29) | (this repo) |
| `stats.v1.3.json` | the producer (T43) | (this repo) |
| `card.v1.json` | the producer (spec F1, private cards in `producer-data`) | (this repo) |
| `findings.v1.json` | the director (`schemchuk/director`, ADR 010) | `schema/findings.v1.json` at `4703e1bd4e89a230e3c412127ff3363f2d81f2e1` |

The owner's repo is the source of truth. A change goes there first by a PR; then this copy is
replaced and the commit above updated in the same PR here.

`stats/v1` is the producer's own: each project that owns a channel writes it with its own
export (Hivewood first), and the producer and the director read the same files. A reader
in another repo copies this file the same way, with the producer's commit.

A minor (`stats/v1.1`) only adds optional fields; the file names it in `contract`, and a
reader checks it against that minor's schema. A reader that does not know the minor refuses
the file by name, so an export moves to a new minor only after its readers know it. `stats/v1.1`
adds likes, comments, shares, subscribers gained, views by traffic source and the ids of the
title and cover; the producer reads both v1 and v1.1.
`stats/v1.2` adds `totals.source` (`analytics` or `public`) and lets `engaged_views` be null: a file
made from the public counters of the Data API (views, likes, comments) says so, and never
writes 0 for what the public counters do not have. A file with no `source` is Analytics.
`stats/v1.3` adds `format` (`short` or `long`: a regular video, Hivewood's Sunday episode) and
`totals.watch_minutes` (YouTube `estimatedMinutesWatched`). A file with no `format` is a Short.
