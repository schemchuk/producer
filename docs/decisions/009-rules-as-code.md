# 009 — Gate, finding and source rules are deterministic code

Status: accepted 2026-12-02 (follows from spec criteria 1, 2, 4, 5)
## Context
These rules decide what may be proposed and what data may be used; they must not drift.
## Decision
Code with tests, thresholds as data in `knowledge/`: the "fast from zero" rule, the
monetization gate (monetized / fallen / may propose), the 7-part proposal check, the lawful
source whitelist (a new source without a whitelist entry fails a test). The model writes
cards and proposals; it never decides these.
## Why
Same as the director's check (director ADR 004): rules a model cannot talk its way around.
## Alternatives
Let the model judge: not testable, criteria 2 and 5 could not be proven.
## Consequences
A change of a threshold is a reviewed change to a file, visible in git.
