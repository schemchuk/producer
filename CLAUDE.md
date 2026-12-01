# Producer

Read BRIEF.md (Volodymyr's intent), docs/studio-map.md (what the studio has now) and
docs/STATUS.md (where we are) before anything else.

The producer's judgement does not depend on the brain: its decisions about channels are not
shaped by his words, his world or his style, and nobody but Volodymyr may influence them.
Building the producer follows Volodymyr's rules for coding agents (decided 2026-12-01): they
come into every Claude Code session from the brain plugin; agents without the plugin read
`~/.local/share/brain/rules/*.md` at session start. This file holds project facts only; where
it says more than those rules, this file wins.

## Process
Built by the gates of the brain (`docs/00-interview.md` .. `docs/03-tasks.md`). No code and
no stack choice before gate 3. Task branches: `feat/<task-id>-<slug>`.

## Neighbours
- `../director`: turns a script into a shot plan. The producer is one of its learning
  sources. Do not change it from this project; hand it findings through an agreed format.
- `assembly` (not started): renders a shot plan into video. Link to the producer is open.
- `../../hivewood` (to move to `../hivewood`), `../../beekeeper-ai-integrator`: his own
  world, not the producer's channels. They live as written; the producer may only
  recommend improvements. Never change them from here.
- `../../postpilot`: publishing and platform numbers. A likely data source for monitoring.
- Accounting (future project, once there is income): the producer must leave room for it.
- Public repository: craft only. Nothing personal and nothing from the private brain.
