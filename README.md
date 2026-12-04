# producer

The producer of a small AI video studio: it decides what is worth making and checks that
it works.

- Watches YouTube for channels that grow fast from zero and learns what they show and how.
- Feeds those findings to [director](https://github.com/schemchuk/director), which plans
  the shots.
- Recommends new channel projects, monitors the channels it started and fixes what fails.
- Opens a new channel only after the previous one is monetized and no earlier one slipped.

**Status:** gates 1-4 closed (interview, spec, architecture, tasks); T01-T15 done: it reads
the retention numbers of the studio's videos and turns them into quality findings for the
director, scans YouTube daily for channels grown fast from zero (one card each), proposes
a channel when the monetization gate is open, launches it after a "так", changes its
settings with a log and one-command undo, and keeps monthly records per project.
Plan: [`docs/03-tasks.md`](docs/03-tasks.md). Decisions: [`docs/decisions/`](docs/decisions/).

## Run

```sh
uv sync
uv run producer --version
uv run producer numbers     # read each project's stats/v1 files into the cache
uv run producer findings    # find quality moments, write findings/<date>.json
uv run producer scan        # today's market scan: queries -> channels -> rule -> cards
uv run producer cards       # statistics over the cards
uv run producer models      # free models' trial: batches, accepted share, models served
uv run producer gate        # may a new channel be proposed now
uv run producer propose --dry-run          # write a channel proposal, send nothing
uv run producer launch <id> --dry-run      # the launch plan: repos, postpilot PR, his steps
uv run producer act <channel> title "..." --why "..."   # change a setting, log and report it
uv run producer undo [act-0001]            # put the old value back (default: the latest)
uv run producer record <project> 2027-02 --cost tool=12.5 --income 3 --minutes 300
uv run producer records [--month 2027-02]  # per project and all projects together
uv run producer his levers                 # the lever map of his projects, places checked
uv run producer his audit --dry-run        # one page per project: the lever that matters most
uv run producer his plan --dry-run         # this week: at most one lever per project, by rules
uv run pytest
uv run pre-commit install   # lint, types and a private-key check before each commit
```

`uv sync` reads the pinned `brain` package from a private repo, so it needs read access to
it. Quality rules: [`knowledge/quality/`](knowledge/quality/); launch steps:
[`knowledge/launch/`](knowledge/launch/); channel actions:
[`knowledge/grow/actions.yaml`](knowledge/grow/actions.yaml).

MIT license.
