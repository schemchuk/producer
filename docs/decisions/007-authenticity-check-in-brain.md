# 007 — The authenticity check lives in the brain, built with F9

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
F9: every piece for Hivewood and the beekeeper factory is checked against the brain. Several
projects need the same check.
## Decision
The check is a function of the brain package, built when the F9 track starts (after the
first own channel and his permission). The producer only calls it; no tasks for it now.
## Why
Shared needs go into the brain (his process rule); building it now is work ahead of need.
## Alternatives
Inside the producer now: Hivewood would duplicate it, and F9 has not started.
## Consequences
Criterion 11 is tested when F9 starts, in the brain and here.
