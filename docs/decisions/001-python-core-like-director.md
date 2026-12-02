# 001 — One Python core, like the director

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
Tests and criteria 2, 5, 9 need real code; the studio already runs Python (director, postpilot, brain).
## Decision
Package `producer`, Python 3.12, uv, one CLI. Model calls through `brain.claude`
(`claude -p`, prompt files, JSON-schema answers). The `brain` package is pinned to a commit.
## Why
One language in the studio; shared runner, bot client and voice come from the brain.
## Alternatives
TypeScript: duplicates the brain's code. Claude sessions with skills only: no tests, the
gate and source rules could not be checked.
## Consequences
The producer depends on a pinned brain package; brain updates are a deliberate bump.
