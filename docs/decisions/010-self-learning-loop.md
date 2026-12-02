# 010 — Weekly self-learning loop, like the director's

Status: accepted 2026-12-02 (follows from spec F12, criterion 9)
## Context
F12: learn weekly from the market, own channels and past advice; never break what works.
## Decision
`producer learn` on the weekly timer. Lessons are changes to `knowledge/` only. Each lesson
is applied alone, the full test suite runs, it is committed if green or dropped and logged
if not. `producer undo-lesson <id>` reverts one. He gets a short weekly summary (only
"working" during the learning month).
## Why
Proven in the director (director ADR 006); git is the lesson log.
## Alternatives
Free model memory: not testable, not reversible.
## Consequences
Lessons that touch thresholds of ADR 009 are tested like any other change.
