# 013 — Growth of his projects: levers live in each project, changed by PRs there

Status: proposed 2026-12-04 (waits for his "так" with track D of `docs/03-tasks.md`)
## Context
Since 2026-12-04 (his word) the producer answers for the promotion of Hivewood and the
beekeeper factory: script, schedule, formats, titles, covers, descriptions, platforms
(spec F9). The brain stays law there: voice, words, world and heroes are his. Both projects
already hold their own levers, mostly inside code and docs: Hivewood's virality model
(`docs/virality-model.md`, weights and the bar), its release time and length limits, its
weekly note (T20); the factory's slots (`factory/slots.yaml`), its post and cover rules
(BRIEF, `episode.yaml` blocks). Their lines and titles are written by their own brain jobs
and approved by him per episode.
## Decision
1. Each project keeps its levers in one plain file of its own (`growth.yaml`), read by its
   code; moving a lever there is a task in that project, by its gates.
2. The producer keeps a map `knowledge/his/levers.yaml`: project -> lever -> file and key,
   allowed range, and whether a change touches words (then it is a brief to the project's
   writer job, never text written by the producer).
3. A change is a PR in the project's repo from a git worktree (the live checkouts commit on
   `main` by their services), with the numbers it rests on in the body, merged by the
   project's own rules once its CI is green. Logged in `records/actions.json` like `act`
   (F6), reported in Telegram, undone by `producer undo <id>` = a revert PR.
4. One lever per project at a time, held for a window long enough to judge it
   (rules as code, ADR 009), so the learn loop (ADR 010) can tell what helped.
5. Cost above 0 EUR or a legal doubt: "так / ні" first, as for own channels.
## Why
Each repo stays the source of truth for itself and keeps its own gates and tests; one agent
per checkout; every change is visible, reasoned and reversible; the producer never holds
his words.
## Alternatives
Settings in the producer's data clone, read by his projects (as own channels do with
`records/settings/`): couples his public projects to a private repo of the producer.
Editing their code directly on each decision: no fixed range, hard to judge and undo.
## Consequences
Hivewood and the factory each get a small "levers to `growth.yaml`" task. Hivewood's weekly
note stays as an input to the producer's weekly plan, not a second decider.
