# Contracts

| File | Owner | Copied from |
|---|---|---|
| `stats.v1.json` | the producer (ADR 011) | (this repo) |
| `findings.v1.json` | the director (`schemchuk/director`, ADR 010) | `schema/findings.v1.json` at `b3b2c57147719fb97fb54301b8d7f5eac0000c88` |

The owner's repo is the source of truth. A change goes there first by a PR; then this copy is
replaced and the commit above updated in the same PR here.

`stats/v1` is the producer's own: each project that owns a channel writes it with its own
export (Hivewood first), and the producer and the director read the same files. A reader
in another repo copies this file the same way, with the producer's commit.
