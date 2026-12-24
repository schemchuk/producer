# Producer

Read BRIEF.md (Volodymyr's intent), docs/studio-map.md (what the studio has now) and
docs/STATUS.md (where we are) before anything else.

The producer's judgement about its own channels does not depend on the brain: those decisions
are not shaped by his words, his world or his style, and nobody but Volodymyr may influence
them. On his own projects the brain is law (authenticity).
Building the producer follows Volodymyr's rules for coding agents (decided 2026-12-01): they
come into every Claude Code session from the brain plugin; agents without the plugin read
`~/.local/share/brain/rules/*.md` at session start. This file holds project facts only; where
it says more than those rules, this file wins.

## Process
Built by the gates of the brain (`docs/00-interview.md` .. `docs/03-tasks.md`). No code and
no stack choice before gate 3. Task branches: `feat/<task-id>-<slug>`.

Every answer that closes a task or finds work owed by a neighbour ends with the open items,
what closes each, and a ready prompt for a new window per project that has work now (his word
2026-12-11, `docs/03-tasks.md` T28). The producer writes the neighbour's task itself, never
leaves it for him to ask.

Whatever the producer leaves in another project's checkout it clears itself before it ends
its work there (his word 2026-12-11): its branches (local and remote), worktrees, stale remote
refs, scratch copies and temp files, and the neighbour's main brought up to date. A branch
or worktree an agent in that project is working in is not the producer's to touch: it says so.

Every neighbour's local `main` is level with `origin/main`, without his reminder (his word
2026-12-15, T37). `scripts/sync-mains.sh` runs at every session start (`.claude/settings.json`)
and again before the producer ends work in a neighbour: it fast-forwards, pushes the service's
`content:` commits, and names what it may not touch (other local commits, a dirty main, the
brain's own). Each line it names the session resolves the same day, or says why it cannot.

## Neighbours
- **`../maestro` runs Hearsay & Stone (his word 2026-12-24, ADR 016):** topics, scripts, dates,
  releases, whether the channel goes on. For `../../history-en` the producer is a service:
  numbers, `producer money`, ElevenLabs quotas, Telegram buttons. It makes no plan and no
  proposal for that channel. Hivewood and @plitkivtsi stay with the producer.
- **Write access (his word, 2026-12-03):** the producer may change every studio project
  except the brain, each only by its own rules and gates, via branches and PRs, one agent
  per checkout. Anything needed in the brain goes to him; the producer never changes it.
- `../director`: turns a script into a shot plan, directed by the producer. The producer is
  one of its learning sources and may change it (its findings format is agreed there).
- `assembly` (not started): renders a shot plan into video. Link to the producer is open.
- `../../../hivewood`, `../../../beekeeper-ai-integrator`: his own projects. Since
  2026-12-04 (his word) the producer answers for their promotion: video, script, schedule,
  formats, titles, covers, descriptions, platforms (spec F9). Brain is law there: never
  change his voice, words, world or heroes; lines come from the brain and pass the
  authenticity check. Not in the monetization gate. Work in them only by each repo's own
  rules and gates, via branches and PRs.
  **Two channels, two projects (his word 2026-12-11):** @plitkivtsi (`UCN2eJhawT5VpakXUYizN_Kg`)
  is Hivewood; since 2026-12-12 (his word, factory T57) it also carries the factory's Ukrainian
  reel, matched by the first line of `post_ua.txt` (factory T60) and never counted as Hivewood's. His main channel "shemchuk" (`UCBitajaLEkWktRwP3-_3UfA`) carries the beekeeper
  factory's reels (postpilot posts them there) next to his own videos, which belong to no project.
  Both are brand channels of one Google account, so one token reads both: name the channel by id in
  every Analytics query, never `channel==MINE` (it answers for shemchuk whatever you meant).
  Telling them apart: a number of the factory is a shemchuk video whose title equals the first
  line of an episode's `post_de.txt` (`beekeeper stats`, T08); anything else on shemchuk is not
  the factory's and is never written to its `stats/` or counted. How to write the numbers: the
  project's own `stats/v1.2` per video; Analytics first; with no Analytics row, public counters
  (views, likes, comments) with `totals.source: public`, `engaged_views` null; never a 0 for what
  YouTube did not give. Hivewood does this since its T56, the factory since its T56 (channel by
  id, `stats/v1.2`, plan id of a drawn reel).
- **shemchuk is the producer's channel (his word 2026-12-17, ADR 015):** the beekeeper factory
  is frozen (bot stopped, no release); the producer may rebuild it or start a new project on
  the channel and publish to the other networks through the factory's postpilot accounts,
  after reporting which. His own videos there stay his: never touched or counted.
  History in English (`../../history-en`, private, his buttons 2026-12-17) goes to a new brand
  channel of the same account, not to shemchuk (`h1-name`). Analytics
  first: `producer money` (distance to YPP) before any new machinery; the self-learning timers
  (producer learn/improve/findings/his-apply/scan, director learn) stay frozen without his word.
- `../postpilot`: publishing and platform numbers. A likely data source for monitoring.
- Accounting (future project): works with the numbers, per project and for all projects
  together; details at its own interview. The producer keeps its records ready for that.
- The whole team is built to be directed by the producer, in the order the producer needs it
  (his word, 2026-12-03). The producer names what it needs next; each project still goes
  through its own gates.
- **Asking him (his word 2026-12-17, T44):** any bot of any studio project that needs an
  action from him asks one clear question with the answers that work for it as buttons (his
  own words still welcome). The producer's own: `bot.ask` / `producer ask`. Each neighbour's
  bot does it by its own task.
- Public repository: craft only. Nothing personal and nothing from the private brain.
