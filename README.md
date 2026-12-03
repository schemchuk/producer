# producer

The producer of a small AI video studio: it decides what is worth making and checks that
it works.

- Watches YouTube for channels that grow fast from zero and learns what they show and how.
- Feeds those findings to [director](https://github.com/schemchuk/director), which plans
  the shots.
- Recommends new channel projects, monitors the channels it started and fixes what fails.
- Opens a new channel only after the previous one is monetized and no earlier one slipped.

**Status:** gates 1-4 closed (interview, spec, architecture, tasks); T01-T14 done: it reads
the retention numbers of the studio's videos and turns them into quality findings for the
director, scans YouTube daily for channels grown fast from zero (one card each), proposes
a channel when the monetization gate is open, and launches it after a "так".
Plan: [`docs/03-tasks.md`](docs/03-tasks.md). Decisions: [`docs/decisions/`](docs/decisions/).

## Run

```sh
uv sync
uv run producer --version
uv run producer numbers     # read each project's stats/v1 files into the cache
uv run producer findings    # find quality moments, write findings/<date>.json
uv run producer scan        # today's market scan: queries -> channels -> rule -> cards
uv run producer cards       # statistics over the cards
uv run producer gate        # may a new channel be proposed now
uv run producer propose --dry-run          # write a channel proposal, send nothing
uv run producer launch <id> --dry-run      # the launch plan: repos, postpilot PR, his steps
uv run pytest
uv run pre-commit install   # lint, types and a private-key check before each commit
```

`uv sync` reads the pinned `brain` package from a private repo, so it needs read access to
it. Quality rules: [`knowledge/quality/`](knowledge/quality/); launch steps:
[`knowledge/launch/`](knowledge/launch/).

MIT license.
