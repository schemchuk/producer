# Contracts

| File | Owner | Copied from |
|---|---|---|
| `stats.v1.json` | the producer (ADR 011) | (this repo) |
| `card.v1.json` | the producer (spec F1, private cards in `producer-data`) | (this repo) |
| `findings.v1.json` | the director (`schemchuk/director`, ADR 010) | `schema/findings.v1.json` at `172a46bb87d60bf7ae34ff23a1a915bc3a999670` |

The owner's repo is the source of truth. A change goes there first by a PR; then this copy is
replaced and the commit above updated in the same PR here.

`stats/v1` is the producer's own: each project that owns a channel writes it with its own
export (Hivewood first), and the producer and the director read the same files. A reader
in another repo copies this file the same way, with the producer's commit.
