# producer

The producer of a small AI video studio: it decides what is worth making and checks that
it works.

- Watches YouTube for channels that grow fast from zero and learns what they show and how.
- Feeds those findings to [director](https://github.com/schemchuk/director), which plans
  the shots.
- Recommends new channel projects, monitors the channels it started and fixes what fails.
- Opens a new channel only after the previous one is monetized and no earlier one slipped.

**Status:** gates 1-4 closed (interview, spec, architecture, tasks); code started with T01.
Plan: [`docs/03-tasks.md`](docs/03-tasks.md). Decisions: [`docs/decisions/`](docs/decisions/).

## Run

```sh
uv sync
uv run producer --version
uv run pytest
uv run pre-commit install   # lint, types and a private-key check before each commit
```

MIT license.
