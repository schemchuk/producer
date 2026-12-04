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
Built in T16 (2026-12-03): the timer is Monday 11:00, after the quality run. A lesson is one
exact text change to a file `knowledge/learn.yaml` allows (never the source list, the gate,
the learning month, actions, launches or proposals). Kept lessons are commits on `main` of
the live clone with a `Lesson:` trailer, pushed over SSH; the log of every lesson (kept,
dropped with the test output, refused, undone) is `records/lessons.json` in the data clone.
A lesson once tried is never offered again. First source: the scan's yield per query.
Second source (T26, 2026-12-04): growth changes in his projects (`producer his apply`),
judged once their window of `knowledge/his/plan.yaml` is over, by the number their rule
fired on, before vs inside the window (margin and minimum videos in `learn.yaml`). Helped: a
value lever's `now` in `knowledge/his/levers.yaml` becomes a lesson; hurt: undone by a
revert PR (`producer.his.undo`); verdicts in `records/his/judged.json`, one per change.
