# $name

Read BRIEF.md (the channel proposal he said "так" to) and docs/STATUS.md (where we are)
before anything else.

Uses Volodymyr's brain: his rules for coding agents come into every Claude Code session from
the brain plugin. Agents without the plugin read `~/.local/share/brain/rules/*.md` at session
start. This file holds project facts only; where it says more than the brain, this file wins.

## Process
Built by the gates of the brain (`docs/00-interview.md` .. `docs/03-tasks.md`). No code and
no stack choice before gate 3. Task branches: `feat/<task-id>-<slug>`.

## Neighbours
- `../../team/producer`: proposed this channel and leads it (its spec F5, F6). It may change
  this repo by its rules and gates and reads the channel's numbers.
- Production goes through the studio chain: director -> assembly -> postpilot. This repo
  builds no copies of those tools.
- Publishing: finished, AI-labelled videos only, as releases in the public repo
  `$release_repo`, by the postpilot publishing contract
  (https://github.com/schemchuk/postpilot/blob/main/docs/publishing-contract.md). Never
  handle social tokens; ask Volodymyr before the first release.
- This repo stays private.
