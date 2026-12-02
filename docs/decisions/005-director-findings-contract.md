# 005 — Findings to the director by a versioned contract; orders by its CLI

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
F3: the producer feeds the director's weekly learning and never changes the director.
## Decision
`findings.v1.json` (schema proposed by a PR in the director's repo and accepted there) is
written to `~/.local/share/producer-data/findings/`, where the director's learning reads it.
Work is ordered through `director direct --contract v1`, JSON in, JSON out.
## Why
Same pattern as the director's own contracts (director ADR 002, 005); each side owns its repo.
## Alternatives
PRs into the director's repo: changes the director. Through the brain: the brain is for his
words, not the producer's knowledge.
## Consequences
The director's learning must be given the path; a breaking change adds `v2` next to `v1`.
