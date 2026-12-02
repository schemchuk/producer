# 004 — Knowledge in the public repo, data in a private one

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
The public repo is a portfolio of craft; cards are market intelligence.
## Decision
Public `producer/knowledge/`: rules, source whitelist, schemas, lessons (YAML, Markdown).
Private `schemchuk/producer-data` (clone `~/.local/share/producer-data`): cards (YAML),
SQLite cache of API answers, monthly records, action log, findings for the director.
## Why
Diffable, testable, rollback by `git revert`, and competitors do not read our finds.
## Alternatives
All public: gives the finds away. Local only: no history, no rollback, no backup.
## Consequences
A second repo to create (his OK); tests use fixtures, never the private data.
