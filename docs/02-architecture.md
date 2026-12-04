# 02 — Architecture

Status: approved 2026-12-02 (his "так", gate 3). Choices 001-008 were picked by him
with buttons on 2026-12-02; 009-010 follow from the spec's acceptance criteria.
Source: `docs/01-spec.md`. Each major choice has a decision record in `docs/decisions/`.

Principle: build it the way the director is built, and reuse what the brain already proved
(`brain.claude` runner, Telegram client, voice, data clone). The producer's judgement on its
own channels never reads the brain's words, world or style.

## Picture

```
 YouTube Data API (free quota, the only market source)        postpilot stats store (read only)
        |  daily slice, <= 8 000 units, cached                        |  own channels' numbers
        v                                                             v
 +------------- producer core (Python, live clone ~/.local/share/producer) --------------+
 |  scan (daily timer): queries -> channels -> "fast from zero" rule -> cards            |
 |  gate: deterministic code: monetized / fallen / may propose                           |
 |  propose: claude -p -> one-page proposal -> completeness check (7 parts) -> bot      |
 |  grow: actions on own channels (title, cover, schedule, ...) -> log -> undo command   |
 |  learn (weekly timer): market + own numbers + past advice -> lessons -> tests          |
 |  knowledge/ (public, plain files): rules, sources whitelist, card schema, lessons      |
 +---------------------------------------------------------------------------------------+
     |  cards, numbers, records         | findings.v1.json        | orders           | так / ні
     v                                  v                         v                  v
 producer-data (private repo,     director reads it in     director CLI ->      producer bot
 clone ~/.local/share/producer-   its weekly learning      assembly ->          (Telegram)
 data): YAML cards + SQLite cache                          channel's public
                                                           release repo -> postpilot
```

## Parts

- **Core**: package `producer` (Python 3.12, uv), one CLI: `scan`, `cards`, `gate`,
  `propose`, `act`, `undo`, `learn`, `record`. Model calls only through `brain.claude`
  (headless `claude -p` within the subscription). ADR 001. One exception on trial: jobs
  listed in `knowledge/models.yaml` with public input only (the cards' words) go to the
  local FreeLLMAPI first, `claude -p` as fallback. ADR 012.
- **Runs**: systemd user timers on his PC (`Persistent=true`, so a missed run happens at the
  next boot): scan daily, learn weekly. ADR 002.
- **Quota**: the weekly scan is split into 7 daily slices of at most 8 000 units; 2 000 stay
  for own channels. Every API answer is cached; a channel already checked is not fetched
  again within its refresh window. A higher quota may be asked later. ADR 003.
- **Storage**: knowledge (rules, source whitelist, schemas, lessons) in this public repo;
  cards, statistics, monthly records and the action log in the private repo
  `schemchuk/producer-data` (YAML + a SQLite cache). Rollback = `git revert`. ADR 004.
- **Director link**: versioned contract `findings.v1.json` (schema agreed by a PR in the
  director's repo), written to the data clone where the director's weekly learning reads it;
  work is ordered through the director's CLI (`director direct --contract v1`). ADR 005.
- **Publishing and numbers**: each channel has a private code repo and a public release repo
  that postpilot reads (publishing contract unchanged); the channel is registered by a PR in
  postpilot with his OK. Numbers come read only from postpilot's stats store. ADR 006.
- **Authenticity check (F9)**: belongs to the brain package, built when the F9 track starts.
  Now only its place and call are fixed. ADR 007.
- **Bot**: own bot "продюсер", systemd user service, long polling, brain's Telegram client and
  voice; owner only; a proposal is open 7 days, silence means "ні". ADR 008.
- **Rules as code**: the monetization gate, the "fast from zero" rule, the 7-part proposal
  check and the lawful source whitelist are deterministic code with tests; the model writes,
  it never decides these. ADR 009.
- **Learning**: weekly loop like the director's: each lesson applied alone, full tests, kept
  or dropped and logged, undone with one command. ADR 010.
- **His projects' growth (F9 since 2026-12-04)**: levers live in each project's
  `growth.yaml`; the producer changes them by PRs there, logged and undone like `act`; the
  words are always written by the project's own brain jobs. ADR 013. Published videos'
  title, description and cover change through an edit release read by postpilot. ADR 014.
- **Skills**: free yt-skills (`yt-viral`, `yt-audit`, `yt-retention`, `yt-research`, ...)
  are vendored and checked the director's way (director ADR 007), used through `claude -p`.

## Secrets (all in `.env`, never in git)

`YOUTUBE_API_KEY`, `PRODUCER_BOT_TOKEN`, `PRODUCER_OWNER_CHAT_ID`, `FREELLMAPI_API_KEY` (T18). Each is asked for only when
the task that needs it starts, with a step-by-step guide.

## Spec changes

- F5 amended 2026-12-02: a private code repo and a public release repo per channel (ADR 006).
- F9 amended 2026-12-04: full access to his projects' promotion (ADR 013, 014, accepted 2026-12-04).

## What he does by hand (F10)

YouTube API key into `.env`; the bot in @BotFather; his OK on creating `producer-data` and
each channel's repos; his OK on each postpilot registration PR.
