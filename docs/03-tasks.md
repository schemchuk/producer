# 03 — Tasks

Status: approved 2026-12-03 (his "так", gate 4). Source: `docs/01-spec.md`,
`docs/02-architecture.md`, ADRs 001-011.
Track D (growth of his projects, ADR 013-014) approved 2026-12-04 (his "так").
One task = one branch `feat/<id>-<slug>` = one PR under ~400 changed non-test lines.
Tests never call Claude, Telegram, YouTube or the web: fakes and recorded answers.
Spec acceptance criteria are marked AC1..AC14.

## Order

Two tracks. The training ground comes first: Hivewood publishes every day, so the team can
learn on real numbers from week one. Own channels follow; their learning month (F2) starts
as soon as T09 runs.

- **A. Training ground for video quality (F9 now):** T01 -> T02 -> T03 -> T04 -> T05 ->
  T06 -> T07 -> T08.
- **B. Own channels:** T09 -> T10 -> T11 -> T12 -> T13 -> T14 -> T15 -> T16 -> T17.
- **C. Free models on trial (ADR 012, added 2026-12-03):** T18.
- **D. Growth of his projects (F9 since 2026-12-04, ADR 013-014):** T19 -> T20 -> T21 ->
  T22 -> T23 -> T24 -> T25 -> T26 -> T27. Goes before the director's tasks: Hivewood
  publishes daily, so every week without a growth decision is lost data. T22 and T23 are
  tasks in Hivewood and the factory, T25 in postpilot, each by its own gates.

What the producer needs from the team, in this order (the team is built by the producer's
needs, his word 2026-12-03):

0. **Track D:** Hivewood T22 and the factory T23 (levers to
   `growth.yaml`), both exports for `stats/v1.1` (T20), postpilot's edit path (T25).
1. **Director:** contract `findings/v1` agreed (T03 here), then the director's own T01-T06
   (plans for Hivewood reels) before its web learning (T10). Its T11 reads the same
   `stats/v1` files as T04 here.
2. **Hivewood:** the `stats/v1` export (T04 here, a task in Hivewood by its gates).
3. **Assembly:** its interview right after the director can direct a Hivewood reel, so plans
   become better videos.
4. **Beekeeper factory:** the same export once Hivewood's works (T08).
5. **Accounting:** its interview when the first cost or income appears (T15 keeps the room).

## Tasks

### A. Training ground for video quality

### T01 — Project skeleton and CI (ADR 001)
- `pyproject.toml` (Python 3.12, uv), package `src/producer/`, CLI `producer --version`,
  ruff, mypy strict, pytest, pre-commit with the brain's leak guard, `brain` pinned to a
  commit, MIT `LICENSE`, README (what, why, status).
- GitHub Actions: lint, types, tests, leak guard. Needs his OK before merge (workflow file).
- **Done when:** CI is green on the PR; `uv run producer --version` works. AC12.

### T02 — Data repo and config (ADR 004)
- Private repo `schemchuk/producer-data`, clone `~/.local/share/producer-data`;
  `config/projects.toml` in this repo: his projects with the path to each `stats/v1`
  export, own channels later. `producer.paths`, `producer.config`.
- **Tests:** config loads; unknown project, missing path and a public data path fail clearly.
- **Needs:** H2.

### T03 — Contract `findings/v1` (ADR 005)
- `schema/findings.v1.json`: one finding = source (project, video id, plan id if any),
  the moment (seconds and share of the video), what the numbers show, the beat or shot id,
  a hypothesis, a confidence, and a rule id; never the text of a line.
- Proposed by a PR in the director's repo, merged there; the same file vendored here with
  its commit.
- **Tests:** sample passes; a finding with line text, without a source or with an unknown
  major fails.

### T04 — Contract `stats/v1` and Hivewood's export (ADR 011)
- `schema/stats.v1.json` here: video id, episode id, plan id (empty until the director),
  published at, views, engaged views, average view percentage, the retention curve
  (`audienceWatchRatio` and `relativeRetentionPerformance` by `elapsedVideoTimeRatio`), and
  the timeline (beats and shots by id with start and end seconds).
- In Hivewood, as its own task by its gates: a daily export to `stats/<video>.json` with
  its existing read-only YouTube Analytics token. Within F9 limits: no change to its
  scripts, heroes, schedule or titles.
- **Tests:** here, schema samples; in Hivewood, a recorded Analytics answer becomes a valid
  file, and a video without enough views is written as "not enough data", not as zeros.

### T05 — Read the numbers of his projects
- `producer numbers [--project hivewood]`: reads every `stats/v1` file, validates it, keeps
  a SQLite cache in the data clone, and joins videos to episodes and plans by id.
- **Tests:** fixtures of three videos; an invalid file is skipped and named; join by id.

### T06 — Quality findings (rules as code, ADR 009)
- Deterministic detectors in `knowledge/quality/*.yaml`: a sharp drop in the first seconds,
  a drop at a beat or shot boundary, a rise (rewatch) at a moment, and a weak finish against
  the project's own median. Each hit points at the beat or shot by the timeline.
- `claude -p` with the `yt-retention` skill only writes the hypothesis text for each hit;
  it never decides whether a hit exists. Output `findings/<date>.json` in the data clone.
- Below 5 videos per project: no finding, only "not enough data".
- **Tests:** curve fixtures hit and miss each detector; the hypothesis step uses a recorded
  answer; no line text in any finding. AC8, AC13.

### T07 — Bot, weekly quality run and live clone (ADR 002, ADR 008)
- Bot "продюсер" on the brain package's Telegram client: owner only, `send report`,
  `send proposal` with "так / ні", 7-day expiry as "ні".
- Live clone `~/.local/share/producer`, systemd user timer: weekly `numbers` -> `findings`
  -> a short Telegram report (what was found, which findings went to the director).
- **Tests:** fake Telegram: buttons, expiry, a foreign chat ignored; timer unit renders.
- **Needs:** H1.

### T08 — Beekeeper factory on the training ground
- The same `stats/v1` export in beekeeper-ai-integrator, as its own task by its rules, and
  its path in `config/projects.toml`.
- **Tests:** in the factory, a recorded Analytics answer becomes a valid file; here, two
  projects read side by side, findings kept per project.
- **Needs:** H3.

### B. Own channels

### T09 — Knowledge files and the lawful source list (F1, F2)
- `knowledge/`: source whitelist, card schema, "fast from zero" rule, proposal template;
  `producer.sources` refuses any source outside the whitelist.
- **Tests:** a source not on the list fails a test. AC2.

### T10 — YouTube Data API with cache and daily slices (ADR 003)
- Client for search, channels and videos; every answer cached in the data clone; daily
  budget of 8 000 units, 2 000 kept for own channels; a channel is not fetched again inside
  its refresh window.
- **Tests:** recorded answers; the budget stops a run; a cached channel costs 0 units.
- **Needs:** H4.

### T11 — Scan and cards (F1)
- Daily `scan` timer: queries -> channels -> the rule -> cards (YAML in the data clone),
  each number with its source; statistics grow over the cards.
- **Tests:** a channel that meets the rule gets a card, one that does not gets none; every
  number names its source. AC1.

### T12 — The learning month (F2)
- The two first learning tasks as written findings: every lawful monitoring source, every
  way for the producer to learn by itself. Only "working" and requests for him in Telegram.
- **Tests:** in learning mode any other message is refused. AC3.

### T13 — Gate and proposal (F4, F7)
- `gate`: monetized, fallen, may propose, as code. `propose`: `claude -p` writes the page,
  the 7-part check blocks an incomplete one, the bot sends it with "так / ні".
- **Tests:** gate cases from the spec; a page missing a part is not sent. AC4, AC5, AC7.

### T14 — Launch a channel (F5, ADR 006)
- After his "так": channel code repo under `studio/channels/`, public release repo, the
  postpilot registration PR; human steps go out one by one.
- **Tests:** dry run creates the plan of repos and steps; nothing is created without "так".
- **Needs:** H5 for each channel.

### T15 — Grow, undo and records (F6, F11)
- `act` and `undo` with an action log; monthly records per project (costs, income,
  production time), readable per project and for all projects together.
- **Tests:** an action is logged and undone by one command; records sum per project and in
  total. AC6, AC10.

### T16 — Self-learning loop (F12, ADR 010)
- Weekly `learn`: market, own numbers, past advice, and the training ground's findings ->
  lessons applied one by one, kept only if all tests pass, logged, undone by one command.
- **Tests:** a lesson that breaks a test is dropped and logged; a kept one rolls back. AC9.

### T17 — Skills check
- `yt-viral`, `yt-audit`, `yt-retention`, `yt-research` vendored with their commit and
  checked the director's way (no network, no shell, writes only where told).
- **Tests:** a skill that calls the network fails the check.

### C. Free models on trial

### T18 — Cards' words by free models, Claude as fallback (ADR 012)
- `knowledge/models.yaml` (job -> writer, input kind, trial end); `producer.freellm`: OpenAI
  chat call to the local FreeLLMAPI, answer checked against the job's JSON schema; `scan`
  asks it first for `card`, falls back to `claude -p` per batch; `records/models.json` log;
  `producer models` report; `freellmapi` entry in `knowledge/sources.yaml`; the key into
  `.env` of both clones (read from FreeLLMAPI's local database, never shown).
- At the trial's end: Claude checks 10 random free-written cards against their data, the
  result goes to him as так / ні (keep or switch back).
- **Tests:** a job not listed, or with input other than public, is refused before any
  request; a bad answer (not JSON, schema error, timeout, server down) falls back to
  `claude -p` and is logged; an accepted batch writes the same cards as today.

### D. Growth of his projects

### T19 — Lever map and the first audit (ADR 013)
- `knowledge/his/levers.yaml`: per project every lever that moves promotion (script: topic
  mix, hook, structure, length, ending, loop; schedule; format; title, cover, description,
  tags; platforms), where it lives now (file and key, or "in code"), its allowed range, and
  `words: true` when a change is only a brief to the project's writer job.
- `yt-package`, `yt-shorts`, `yt-script`, `yt-plan` vendored and checked like T17.
- `producer his audit [--project]`: numbers (T05) + the two channels' public data (T10) +
  `yt-audit` -> one page per project: where it stands, the one lever that matters most.
  Sent in Telegram as "working" during the learning month (T12).
- **Tests:** the map loads; a lever without range or place fails; an audit without enough
  videos says so instead of guessing; no line text in the page. AC12, AC13.

### T20 — Contract `stats/v1.1`: the numbers growth needs
- Optional fields next to v1: likes, comments, shares, subscribers gained, views by traffic
  source (Shorts feed, search, channel, external), publish time, title and cover version.
  `producer.contracts` reads v1 and v1.1; `numbers` keeps them in the cache.
- Exports in Hivewood and the factory add them, each as a small task there by its gates
  (same read-only Analytics tokens).
- **Tests:** v1 files still pass; a v1.1 sample passes; a recorded Analytics answer becomes
  a valid v1.1 file in each project.

### T21 — Weekly growth plan for his projects (ADR 009, 013)
- `producer his plan`: per project, from the numbers and the lever map, rules as code pick
  at most one lever to change this week (a lever stays put for its window, default 14 days
  or 10 videos), the model writes only the reason; Hivewood's weekly note (its T20) is an
  input. Plan in `records/his/<date>.json` of the data clone; a section in the weekly report.
- **Tests:** a lever inside its window is not picked again; a change out of range or with
  `words: true` written as text is refused; under the minimum videos: "not enough data".

### T22 — Hivewood: levers to `growth.yaml` (task in Hivewood, ADR 013)
- In `../../../hivewood`, by its gates: release time, length range, virality weights and
  bar, topic and hero mix, title and cover rules move into `growth.yaml`, read by its code;
  defaults equal today's behaviour.
- **Tests (there):** a changed value changes the cycle's behaviour; an out-of-range value
  fails `hivewood validate`; today's episodes build the same.

### T23 — Factory: levers to `growth.yaml` (task in the factory, ADR 013)
- In `../../../beekeeper-ai-integrator`, by its gates: slots, length, hook and post rules,
  cover rules into `growth.yaml` (`factory/slots.yaml` folds in or is pointed to).
- **Tests (there):** same as T22.

### T24 — Apply and undo a growth change (ADR 013)
- `producer his apply <plan-id>`: a git worktree of the project, the change in its
  `growth.yaml`, the project's tests, a PR with the numbers in the body, merged by the
  project's rules after green CI; logged in `records/actions.json`, reported in Telegram.
  `producer undo <id>` opens and merges the revert. Cost or legal doubt waits for "так".
- **Tests:** against a temporary git repo: a change becomes one PR-ready commit in a
  worktree, the live checkout is untouched; undo restores the old value; a failing project
  test stops it and logs why. AC6, AC7, AC14.

### T25 — Edit published videos (task in postpilot, ADR 014)
- In `../postpilot`, by its gates and ADR: `edit/<video>-<n>` releases from a project repo
  change title, description and cover on YouTube (`videos.update`, `thumbnails.set`), AI
  label and checks kept, result reported. Here: `producer his edit <project> <video>` orders
  the new packaging from the project's writer job (a brief, never text) and publishes the
  edit release; logged and undone like T24.
- **Tests:** there, recorded YouTube answers; here, the release manifest passes its schema
  and holds no text written by the producer.
- **Needs:** H7.
- **Done (2026-12-04):** postpilot ADR 029 / T35a-b; Hivewood T27 (`hivewood
  repack`, he approves in its bot); here `producer his edit` and its undo, the project's
  command in `config/projects.toml` (`edit`); the factory's T41 (`beekeeper repack`).

### T26 — Learn from his projects' changes (ADR 010)
- `learn` gets a fourth source: each applied lever's numbers before and after its window,
  per project. A change that helped becomes a lesson (a default in the lever map or a rule
  for own channels); one that hurt is undone and logged.
- **Tests:** a recorded before / after pair keeps or undoes the change; a window not yet
  over is not judged. AC9.

### T27 — Comments (F9, words stay his)
- `yt-comment` vendored; `producer his comments`: sorts new comments by which deserve an
  answer, the project's own brain job drafts the reply in his voice, he approves each reply
  in the project's bot; posting through postpilot (a task there, like T25).
- **Tests:** a draft not written by the project's job is refused; nothing is posted
  without his approval.
- **Needs:** H8.
- **Done (2026-12-04):** postpilot ADR 030 / T36a-b / #107; Hivewood T28 (`hivewood reply`,
  schemchuk/hivewood#44) and the factory's T42 (`beekeeper reply`,
  schemchuk/beekeeper-ai-integrator#75), each approved in its own bot; here `yt-comment`
  vendored, `producer his comments` (`knowledge/his/comments.yaml`, `reply` in
  `config/projects.toml`, daily timer 19:00).

### T28 — Hand-off: every answer ends with the next window's work (his word 2026-12-11)
- **Why:** when he talks to the producer and runs a whole project from its folder, the
  producer finished a task in a neighbour (assembly T18) and left it there: no next prompt
  for a new window, no word on what closes the open task. He had to ask.
- **Rule:** an answer that closes a task, or learns that another project owes work (a task
  written in a neighbour, a blocker found in an acceptance), ends with (1) the open items
  and exactly what closes each (who, which task, which file or command), and (2) a ready
  prompt for a new window per project that has work now, in his order: project, task id,
  what to read first, branch and PR rules, what not to touch, "answers only in Ukrainian".
  Not "later": the producer writes the task into the owner's `docs/03-tasks.md` itself
  (branch, PR) and then hands him the prompt. If nothing is open, it says so in one line.
- **Where:** the producer's session start (`CLAUDE.md` Process) and the project handoff in
  `docs/STATUS.md` (Next step names the prompt, not only the task).
- **Tests:** none in code; checked by him reading the next closing answer.
- **Done (2026-12-11):** the rule is in `CLAUDE.md`; the first use is Hivewood T55 (PR #97).

### T29 — `stats/v1.2`: the source of the totals (his word 2026-12-11)
- **Why:** Hivewood's export wrote zeros for @plitkivtsi because its Analytics token belongs to
  the channel "shemchuk". Zeros read as results; the numbers must say where they come from.
- **Change:** minor `stats/v1.2` (`schema/stats.v1.2.json`): `totals.source` is `analytics` or
  `public`; `engaged_views` may be null (the public counters have none, never 0). `producer
  numbers` caches the source (`videos.totals_source`, cache version 3) and marks public rows.
  The director's copy follows (its T-task), then Hivewood's export moves to the minor.
- **Accept:** a public-counters file passes the check and is cached with its source; a v1.1 file
  cannot carry either change; `producer numbers --project hivewood` shows the right views.
- **Tests:** `tests/test_stats_v1_2.py`, `tests/test_numbers.py`.

### T30 — Views by look: the old style against the new (his word 2026-12-12)
- **Why:** "не забувай про моніторинг переглядів". Hivewood switched to the drawn look on
  2026-12-11 (its T49); the factory follows (its M7, ADR 013). Whether the new look brings
  views must show in numbers, per project, not by feeling.
- **Change:** `producer numbers` marks each video's look: `drawn` when its `stats` file names a
  plan id whose plan came from the director, else `classic` (a project may say its switch date
  in `config/projects.toml`, `drawn_since`, for videos without a plan). The weekly report gets
  one block per project: views (median and per video), average view percentage and engaged
  views, classic against drawn, with the count of each and "not enough data" under 3 drawn
  videos; public-counter rows marked as such.
- **Accept:** on the live data Hivewood's 013 on count as drawn, 002-011 as classic; the factory's
  reels all classic until its T55; the weekly report carries the block.
- **Tests:** `tests/test_numbers.py` (look by plan and by date), report block with and without
  enough data.
- **Depends:** factory T56 (its `stats/v1.2` by channel id) for the factory's side.

### T31 — A change the project's checks refuse: a plain message and a retry (2026-12-14)
- **Why:** on 2026-12-14 both items of the weekly plan (`hivewood` `loop`, `beekeeper` `length`)
  were refused by the projects' own tests, which read the live `growth.yaml` (fixed there:
  Hivewood T62 #112, factory T58 #96; applied by hand after: his-0004 #113, his-0005 #97). Two
  gaps here: he got the tail of the pytest output in Telegram, and an item refused by checks is
  closed (`pending` skips `REFUSED`), so after the neighbour's fix nothing applies it.
- **Change:** a refusal by the project's checks or CI gets its own status (`BLOCKED`, the reason
  kept in the log), stays pending for the rest of the plan's week and is tried again by the
  daily run of `producer his apply`; he gets one plain line in Ukrainian (project, lever, which
  test failed, that the producer writes the project's task), never the raw output; the
  producer writes the neighbour's task itself (T28). A refusal by him stays `REFUSED`.
- **Accept:** a fake project whose tests fail, then pass: first run BLOCKED and one message;
  second run applies it; his "ні" is never retried.
- **Tests:** `tests/test_his.py` (no network).
- **Done (2026-12-14):** `grow.BLOCKED`; `his.ChecksFailed` (checks or red CI) keeps the item's
  own action, logs the reason, sends one line naming the failing tests (`his.failing_tests`
  reads pytest's summary); `his.pending(cfg, today)` keeps blocked items for the plan's week
  only; `his.blocked` lists them; `producer-his-apply.timer` daily 10:00.

### T32 — A zero in the learning summary says why (his word 2026-12-14)
- **Why:** on day 12 of the learning month he got "уроків збережено 0, відкинуто 0" and nothing
  else, the second Monday in a row: "ти махорку куриш під столом?". The reasons were known
  (each source short of evidence) but the "working" message dropped them, and the notes on his
  projects' changes still in their window never reached the summary at all.
- **Change:** `learn.message` lists what each source still lacks whenever no lesson was kept or
  dropped, in the learning month too; `producer learn` passes the his-projects notes into it.
- **Accept:** the live dry run of 2026-12-14 shows six lines: Hivewood loop 0 of 10 videos,
  factory length 0 of 10, market 2 of 4 runs, own channels, his answers, findings.
- **Tests:** `tests/test_learn.py` (a zero with reasons, inside and after the month).

### T33 — The weekly summary says what grows from zero (his word 2026-12-14)
- **Why:** "ти маєш започатковувати проект, який має бути супер-пупер. як ти незнайку маєш
  справитися?" The scan had 221 cards, each with what the channel shows, how it is made and
  why it grows, and the learning loop read none of it: its only market lesson drops a query.
- **Change:** `knowledge/market/formats.yaml` (formats as regexes over a card's `shows`/`made`;
  `risk: law` is counted, never ranked; lessons may change it); `producer.patterns` groups the
  cards, ranks formats by median views per day (at least `min_channels`), keeps each run in
  `records/patterns.json` and names how a format moved since the run before. `producer learn`
  puts the top formats into the weekly summary, in the learning month too.
- **Accept:** the live dry run of 2026-12-14 names kids' stories, animals, money from 221 cards;
  reused clips (four channels, highest views) are not named.
- **Tests:** `tests/test_patterns.py`, `tests/test_learn.py` (market part in the summary).

### T34 — Learn every day, and improve the learning every day (his word 2026-12-14)
- **Why:** "мені не потрібно щоб ти виконував завдання лише тоді як я наштрополив тобі вуха.
  ти маєш щоденно вчитися і в тебе є завдання вдосконалювати процес навчання." The learning
  ran on Mondays only, and its own process changed only when he pushed.
- **Change:** `producer-learn` runs daily; he hears of it on Mondays and on days something
  changed (a lesson, a judged change, the market's top formats). New `producer improve`
  (daily 12:00): Claude Code, headless in a fresh clone, picks the weakest point of the
  learning by `prompts/improve-learning.md` and commits one task with code and tests. The
  producer keeps it only when every changed file is on `improve.ALLOWED` (the learning's own
  code, its knowledge files, tests, the task list: never the gate, sources, the learning month,
  deploy, CI, the prompt or `improve.py`), the tests pass and CI is green; then merges and pulls
  the live clone. One line to him a day; the log in `records/improve.json`.
  Formats are judged by the market, not by what the studio makes today ("чому ти зациклився на
  2д відео?", his word 2026-12-14): each top format names its tools, and the prompt turns a
  missing capability into a proposal to him, never a reason to drop the format.
- **Accept:** a live run on 2026-12-14 ends merged or with a plain reason; the timers are on.
- **Tests:** `tests/test_improve.py` (fake agent and hub, local origin: merged, a file outside,
  no task, red tests, red CI, nothing found), `tests/test_learn.py` (when he hears of it).

### T35 — The formats see every card, and the summary names the ones they miss (learning run 2026-12-14)
- **Why:** the formats of T33 caught 168 of the 221 cards. The other 53 (a quarter, median
  views per day above most ranked formats) were counted nowhere and the summary did not say
  they exist: moral and family dramas, faith stories, science and body explainers, wildlife and
  birds, sleep music. A cluster the list lacks can never reach the first channel proposal.
- **Change:** `knowledge/market/formats.yaml` gets `moral-drama`, `faith`, `science`,
  `relax-music` and a wider `animals` (birds, wildlife, predators), each match checked on the
  live cards against mixing (no "ambient" village scenes in music, no anime "what-if" in
  science). `patterns.unmatched` finds the cards no format catches; each run keeps their count
  in `records/patterns.json` (`unmatched`) and the summary ends with one line: how many, of
  how many, their median views per day, so a missing format shows instead of hiding.
- **Accept:** the live dry run of 2026-12-14 leaves 15 of 221 cards without a format (was 53);
  science and the body enter the top three; the summary names the 15.
- **Tests:** `tests/test_patterns.py` (loose cards counted, logged and named; none named when
  all are caught; the live file catches each new cluster and does not mix the neighbours).

### T36 — Findings reach the director before it learns, and the producer watches it learn (his word 2026-12-15)
- **Why:** "режисер ... робить вигляд роботи, нічого не вчиться". The producer is one of its
  learning sources and fed it nothing: findings are made by the weekly run at 09:30, the
  director learned at 09:00 (on 2026-12-14 it read 0 findings, the producer wrote 5 at 09:34).
  Director T21-T23 make it learn daily; Hivewood T65 gives its numbers the plan id.
- **Change:** new `producer-findings.timer`, daily 08:30: `producer numbers` then `producer
  findings`, data clone committed and pushed, no message (the weekly run keeps its own). The
  weekly report gets a block "Режисер": lessons kept, dropped and rolled back in the week (from
  the director's live clone, `git log` trailers `Lesson-Id`), its first-answer pass rate when
  T22 writes it, new entries of its `knowledge/wanted-checks.yaml`, each one written as a
  director task by the session that reads it (T28).
- **Accept:** the timer runs before 09:15; a week with no kept lesson says so in the block.
- **Tests:** the block from a fake director clone (lessons, none, a wanted check); the timer
  unit's time.
- **Done (2026-12-15):** `producer daily-findings`, `deploy/producer-findings.timer` (08:30,
  at most 2 min late), `producer.directing` and `[director] clone` in `config/projects.toml`;
  tests `tests/test_directing.py`, `tests/test_weekly.py`, `tests/test_bot.py`. The live block
  on 2026-12-15: 5 lessons kept, lively-comedy 1 of 1 first answers, 2 new wanted checks
  (`loop-first-last-alike`, `payoff-near-end`), written as director T24.

### T37 — Every neighbour's main is level with its origin, unprompted (his word 2026-12-15)
- **Why:** "синхронізувати локальну гілку майн і орігін майн у всіх суміжних проектах. зробити
  це правилом, щоб агент виконував без нагадування." On 2026-12-15 Hivewood's main held 32
  unpushed `content:` commits and was one behind; the brain's checkout was 55 behind.
- **Change:** `scripts/sync-mains.sh` (fetches in parallel; behind: fast-forward, also when main
  is not checked out; ahead by `content:` commits only: merge origin and push; other commits,
  a dirty main, an operation in progress, the brain's own commits: named, not touched; the
  brain is never pushed). A SessionStart hook in `.claude/settings.json` runs it; CLAUDE.md
  makes resolving what it names part of the session.
- **Accept:** the live run after the manual sync of 2026-12-15 prints "mains: all level".
- **Tests:** `tests/test_sync_mains.py` (level, behind clean, behind on a task branch, behind
  dirty, content ahead with origin ahead too, other commits ahead, the brain).

### T38 — The daily improvement goes on through the free router when Claude hits its limit (his word 2026-12-15)
- **Why:** "я ж підключив глобально якийсь замінник, коли ліміт падає." The 12:00 run of
  2026-12-15 failed with "claude: You've hit your 5-hour limit": `improve.claude` called
  `claude -p` directly, and the brain's global fallback (T20, ADR 014) takes only tool-less
  jobs, while this one edits code.
- **Change:** on a reached limit or a logged-out Claude Code, `improve.claude` runs the same
  Claude Code again against the local FreeLLMAPI, which speaks the Anthropic Messages API
  (`ANTHROPIC_BASE_URL`, its key, model `auto`): same tools, same prompt. The guards stay as
  they are (allowed files, full tests, green CI). The key and the switch are the brain's
  (`FREELLMAPI_API_KEY`, `BRAIN_FREE_FALLBACK=0` turns it off). The line for him names the
  free router; the input is this public repo only.
- **Accept:** the rerun of 2026-12-15 ends with a line, not "не вдалось: claude: ...limit".
- **Tests:** `tests/test_improve.py` (limit goes to the router with its env; switched off or
  no key: Claude's error; another error does not fall back).

### T39 — Shorts and long videos are counted apart, and long videos get their own median (learning run 2026-12-15)
- **Why:** a format was ranked by one median of views per day over Shorts and long-video
  channels together, and its `shorts` count was any "short" in the card's `made`: "short story
  clips of a couple of minutes" counted as Shorts (139 of 228 cards, the real Shorts are 99).
  The summary showed neither. A Shorts view is worth far less than a long-form one, and the
  first channel proposal must say which of the two it grows: on the live cards the long
  videos of the top formats grow 24-83k views a day against 167-205k for the whole format,
  and the best format in long videos is not in the top three at all.
- **Change:** `knowledge/market/formats.yaml` gets `length` (regexes on `made` for Shorts and
  for long videos, lessons may change them; both or neither: unclear, counted in neither,
  since Shorts run up to three minutes). `patterns.length` classifies a card; each `Stat` keeps
  Shorts, long videos and the long ones' median (also in `records/patterns.json`). Each top
  format's line names "Shorts: n, довгі: m (x на день)", and one more line names the format
  best in long videos among those with at least `min_channels` long-video channels.
- **Accept:** the live dry run of 2026-12-15 counts 99 Shorts and 71 long-video channels of
  228; the kids' format shows 11 long-video channels at 27k a day against 169k for all; twist
  mini-stories are named best in long videos (135k a day).
- **Tests:** `tests/test_patterns.py` (the live file on Shorts, long and unclear `made`, also
  the non-breaking hyphen; counts and median apart; the summary's split and best long line;
  none without enough long channels; kept in the log; a bad regex refused).

### T40 — The brain's free fallback takes jobs with tools too (his word 2026-12-15)
- **Why:** the brain's T21 (brain PR #32): FreeLLMAPI now takes over jobs with tools too (write, WebSearch, WebFetch), when Claude is at its limit or logged out; his word 2026-12-15 «впровадити для всіх неуків в суміжних проектах».
- **Change:** the pinned brain moves from d27a319 to b6da77d (`pyproject.toml`, `uv.lock`).
- **Accept:** the full suite passes on the new brain; the next job that meets Claude's limit goes on (trace in `~/.local/state/brain/fallback.jsonl`, `"path": "claude"`).
- **Tests:** the suite itself (no network).

### T41 — Money per view, not views: the audience has its price (his word 2026-12-15)
- **Why:** "ютуб має різні ціни за перегляд різного контенту ... як ми маємо заробити
  побільше, а не морочити людям пейси величезною кількістю переглядів. Отже аудиторія також
  має свою ціну." The market was ranked by views per day alone, and the proposal read the
  most viewed cards. On the live cards 93 of 228 channels are from India, Pakistan, Nepal or
  Bangladesh, where 1 000 views pay 10-50 times less than in the US or Germany; Shorts pay
  3-14 % of long videos; kids' content a tenth of the average.
- **Change:** `knowledge/market/value.yaml` (creator RPM by country for long videos and for
  Shorts, a niche factor per format, sources and date; lessons and the daily improvement may
  change it); `producer.value` prices a card: views per day x RPM(country, length) x niche,
  an unclear length priced as Shorts, a missing country as a world mix. `patterns` ranks
  formats by median money a day, names views beside it, finds the best long-video format by
  money and adds a line on the cheap audience; `propose.pick` gives the model the cards that
  earn most, each with its length and estimate, and the prompt's monetization part names the
  audience, length, niche and money a month. `prompts/improve-learning.md` judges by money.
  The research with every gradation: `docs/learning/03-value-of-a-view.md`. Spec F1, F4
  amended.
- **Accept:** the live dry run of 2026-12-15 ranks the formats by money and names the cheap
  audience; a US long-video science card outranks an Indian Shorts card with 30x its views.
- **Tests:** `tests/test_patterns.py` (money outranks views, niche factor, unclear as Shorts,
  the cheap-audience line, every live format priced, a bad file refused, lessons may change
  it), `tests/test_propose.py` (the pick and the task's estimate).

### T42 — A card without a country is priced by the audience it names (learning run 2026-12-16)
- **Why:** T41 prices a view by the channel's country, but 64 of 236 live cards have none
  and were priced as a world mix ($1.00 per 1 000 long views, $0.05 for Shorts). About a
  third of them say outright that their audience speaks Hindi, Telugu, Tamil, Bengali,
  Ukrainian or Portuguese: their views were counted 3-7 times dearer than they sell. That
  inflated exactly the formats that grow on such audiences: on the live cards science was
  first at ≈ $58 a day, and with its audiences priced truly it is ≈ $34 and second.
- **Change:** `knowledge/market/value.yaml` gets `audience` (country -> regex on the card's
  `shows`, `made`, `why`: a language or a nation made for; words that are often a topic count
  only beside speech or viewers; languages of many dear and cheap countries name none; lessons
  may change it). `value.country(card, prices)` keeps the channel's own country and, without
  one, takes the country its card names (also the region of `channel.language`, "en-IN");
  several named: the dearest, so a guess never prices below what the words allow; none: the
  world mix as before. Money, the cheap count and the proposal's pick use it; the cheap-audience
  line says how many countries were so taken and how many stay unknown.
- **Accept:** on the live cards the guess agrees with YouTube's own country on 64 of the 71
  cards that have both (the rest mostly another cheap country); 22 of the 64 cards without a
  country get one (18 IN); the dry run names them in the cheap-audience line.
- **Tests:** `tests/test_patterns.py` (a Hindi card without a country priced as IN, its own
  country wins, nothing named stays the world, the language's region; a topic word is no
  audience; several named take the dearest; the summary names the guessed and the unknown;
  a bad regex refused).

### T43 — `stats/v1.3`: a long video and its watch time (Hivewood T68, his "так" 2026-12-15)
- **Why:** Hivewood's Sunday episode (its T68) is a regular YouTube video of 4-6 minutes; its
  numbers must not be read as a Short's, and a long video earns by the minutes watched (T41).
  `stats/v1.2` has room for neither.
- **Change:** minor `stats/v1.3` (`schema/stats.v1.3.json`): optional `format` (`short`,
  `long`; absent is `short`) and `totals.watch_minutes`. `producer numbers` caches both
  (cache version 5). The director's copy follows, then Hivewood's export moves to the minor.
- **Accept:** a long file with its watch minutes passes and is cached with its format; a v1.2
  file cannot carry either.
- **Tests:** `tests/test_stats_v1_3.py`, `tests/test_numbers.py`.

### T44 — Every request to him is a question with the answers that work (his word 2026-12-17)
- **Why:** "коли боту будь-якому з суміжних проектів потребується дія від мене, нехай він
  чітко визначає питання і дає варіанти відповідей, які його влаштують". Only proposals had
  buttons ("так / ні"); a session's question and his launch steps came as plain text.
- **Change:** `bot.ask`: one question (context lines, the last line the question with "?"),
  2-4 different answers of up to 40 characters as buttons, one a row; what 7 days of silence
  mean is one of them or "без відповіді"; his own words still go to `replies.jsonl`. A
  question is a "request", so it passes in the learning month. `producer ask` for sessions,
  `producer asked` for his answers. Launch steps go out as questions ("Зробив", "Не виходить,
  допоможи"). Each neighbour with a bot gets its own task for the same rule (T28).
- **Accept:** a vague question (no "?", one answer, five, two alike, silence outside the
  answers) is refused before it is sent; his button is recorded as his answer.
- **Tests:** `tests/test_ask.py`, `tests/test_launch.py`.

### T45 — Analytics first: distance to money, the self-learning frozen (his "так" 2026-12-17, ADR 015)
- **Why:** "потрібно перейти в максимально спрямований на аналітику режим ... ти далі видаєш
  більшість нулів". Two weeks of learning kept no lesson; the scan missed the YPP change of
  2027-02-01 (8 000 h / 20 M Shorts, Shorts revenue only at 10 M+ in 90 days).
- **Change:** `knowledge/market/ypp.yaml` (the rules by date, sourced); `producer money` and
  the weekly report's first block "Відстань до грошей": per project Shorts views in 90 days and
  long-video watch hours in 365 days against the rule that holds when it could apply, the pace
  of 28 days and when it gets there, or "ніколи". The learning month may be closed by his word
  (`closed`, `closed_by`), closed 2026-12-17. Timers frozen: learn, improve, findings,
  his-apply, scan, and the director's learn.
- **Accept:** live `producer money` shows Hivewood and the factory against 8 000 h / 20 M.
- **Tests:** `tests/test_money.py`, `tests/test_learning.py`, `tests/test_weekly.py`.

### T46 — The shemchuk channel: the producer's first project (his word 2026-12-17, ADR 015)
- **Why:** "можеш брати під управління канал shemchuk ... можеш заморожувати фабрику ... або
  запускати новий проект. можеш публікувати в решту соцмереж ... (даш звіт які плануєш взяти)".
- **Change:** a report to him of the networks taken from postpilot's factory accounts; the
  niche picked by outliers (`yt-viral`, `/watch` on the videos themselves) and money per view;
  a plan of long videos first with Shorts as the way in; the production path compared on one
  piece (lemo-opuscar, Wan on Comfy, our assembly); then the project by its own gates.
- **Accept:** his "так" to the plan; the first long video out on shemchuk.
- **Progress 2026-12-17:** niche: history in English (his button, `t46-niche`); networks asked
  (`t46-networks`); plan and paper comparison in `docs/learning/05-shemchuk-plan-and-pipelines.md`.

### T47 — One piece, two real pipelines (T46) — done 2026-12-17, his pick `t47-pick`: lemo-opuscar
- **Why:** the paper says lemo-opuscar; a video decides. Nothing bought.
- **Change:** a researched 90 s opening of episode 1 (`yt-research`, `yt-script`), made by
  lemo-opuscar (flat 2D, Kokoro voice) and by assembly from a director plan; Wan only if he
  signs up for Comfy Cloud's 5 free runs. Measured: agent time, render time, money, `/watch`
  of both; he picks by buttons.
- **Accept:** both files (or the reason one failed) and his pick; the pick goes into the new
  project's gate 2 (architecture), the interview (gate 0) runs in parallel.

## His steps

One at a time, each when its task starts, one direct link each.

- **H1:** a new bot in BotFather (name "продюсер"), token into `.env` (T07).
- **H2:** OK to create the private repo `schemchuk/producer-data` (T02).
- **H3:** read-only YouTube Analytics for the beekeeper factory's channel, like Hivewood's
  H7 (T08).
- **H4:** a YouTube Data API key into `.env` (T10).
- **H5:** "так" on each channel proposal, then its accounts (T14).
- **H6:** OK in chat to merge T01 (it adds `.github/workflows/`).
- **H7:** consent for the `youtube.force-ssl` scope for @plitkivtsi and "shemchuk" in
  postpilot (T25).
- **H8:** OK to post comment replies in his name after his approval of each (T27).

### T48 — history-en counted in the distance to money (history-en gate 4, N2)
- `config/projects.toml`: `history-en`, `kind = "own"`, `stats` = its `stats/` (written by its
  `hs stats`, its T11). Until that folder exists the full read lists it as "no stats export
  yet" and goes on; named on purpose, it fails clearly as before.
- **Tests:** a fixture `stats/v1.3` long video of history-en: watch hours summed against
  8 000, the line shown; the other project's numbers unchanged; a folder not there yet does
  not stop the full read.

### T49 — ElevenLabs credits split, history-en first (his word 2026-12-18)
His words: Hivewood and history-en start using ElevenLabs; a counter and quotas, history-en
first; nothing may fail because a quota ran out.
- `producer eleven [--no-write]`: the account's credits of the period from ElevenLabs
  (`/v1/user/subscription`, spend by product from `/v1/usage/character-stats`; source
  `elevenlabs-api` in `knowledge/sources.yaml`), each project's spend from assembly's
  `*.gen.json` sidecars under its folder dated in the period, the rest "not by a project".
- `config/elevenlabs.toml`: history-en 60%, Hivewood 30% (T53: 30% and 60%), reserve 10% that only the `first`
  project (history-en) may spend. Writes `eleven-quota/v1` to
  `~/.local/share/producer/elevenlabs-quota.json` (root, quota, used, left per project,
  `account_left`), the file assembly checks before a call (assembly task).
- **Never a failure from a quota:** a failed read keeps the old quota file and exits 1; the
  quota is a limit on generation only: assembly falls back, the render and publishing go on
  (assembly, Hivewood, history-en tasks).
- `deploy/producer-eleven.timer`: every 6 hours.
- **Tests:** `tests/test_eleven.py` (period from the reset date, sidecars by folder and date,
  history-en eats the reserve and Hivewood never, the quota file, the key, an API failure
  keeps the old file).

### T50 — A neighbour's fallback reaches him the same day (2026-12-23) — done
- **Why:** Hivewood's assembly render failed on 023, 024 and 025 (2026-12-21..23) and fell back
  to its own render with no music bed: the director wrote `sound` in Ukrainian after Hivewood's
  T76, assembly made the id `''` of it. The log said so every morning; the producer did not read
  it and he learned it from assembly. Fixed in director T29 (#51).
- **Change:** a daily timer reads the user journal of the studio's units for the day's
  fallbacks and refusals (`assembly path failed`, `music bed not made`, `plan sounds that fit
  none of ours`, a failed unit) and sends him one message naming the project, the episode and
  the first reason; nothing when the day was clean. Not a guess at the fix.
- **Accept:** a journal fixture with the three 025 lines gives one message naming 025 and the
  sound; a clean day gives none.
- **Tests:** fixtures only, no network.

### T51 — A calm evening report: only what still stands, and whether he is needed (2026-12-25) — done
- **Why:** the report of 2026-12-25 listed six planned restarts of Hivewood's bot (it exits with
  status 3 after "code changed"), units that had already run fine again and a reel that had been
  rebuilt; it did not say whether he had to do anything. The one of 2026-12-24 never reached him
  (`sendMessage: ConnectError`, no retry).
- **Change:**
  - a failure with exit status 3 after the unit logged "code changed" is not counted;
  - what worked later the same day is left out: a unit with a later `Finished` or `Started` (a
    unit that stays up and failed 3 times or more is still named), and a render fallback
    with a newer assembly record next to the episode's video;
  - the first line says what is needed from him: nothing when all that is left are units still
    retrying on their own (under 3 failures), else to open a producer window;
  - a report that was not sent is retried (`Restart=on-failure` of the unit), and the report
    does not list its own unit.
- **Accept:** a day of planned restarts and recovered failures sends nothing; a message's first
  line names his action or says there is none.
- **Tests:** fixtures only, no network, no neighbour's files.

### T52 — The evening report sees cycle stops and loses no evening (2026-12-25) — done
- **Why:** Hivewood's `daily cycle stopped: …` lines were in no pattern of the report, and a
  failure after 21:30 reached no report: each run read only its own calendar day. Hivewood's
  T96 also changed assembly's failure line to `assembly path failed, no video`.
- **Change:**
  - `daily cycle stopped: …` and `<episode>: release failed: …` are named, unless later ticks
    went through: the cycle says nothing on success and is tried every 15 minutes, so a stop
    that did not come back for 45 minutes while the bot kept running is over. A stop that
    lasted to midnight, or after which the bot was stopped, still stands;
  - `assembly path failed, no video` is named, and left out once assembly rendered the reel;
  - a run reads the journal from where the last sent (or clean) run stopped, else from
    yesterday 21:30, at most 7 days back; `--day` still reads that calendar day.
- **Accept:** a stop that recovered is not named, one still coming is; a failure logged at
  22:00 is in the next evening's report, also after a send that failed.
- **Tests:** fixtures only, no network, no neighbour's files.

### T53 — Hivewood takes most of the ElevenLabs credits (his word 2026-12-27) — done
- **Why:** on 2026-12-27 Hivewood had spent 10 715 of its 11 960 credits with two weeks of the
  period left; history-en had spent 1 293 of 23 920 and re-uses its music.
- **Change:** `config/elevenlabs.toml`: Hivewood 60%, history-en 30%, reserve 10% (history-en is
  still `first`). First 50/40 the same day (#92); Hivewood's sounds alone need about 10 700 to
  the period's end (770 a long reel), more than the 9 200 that left. Hivewood saves music on its side (its T103), never sounds (his word).
- **Accept:** `producer eleven` shows Hivewood about 13 200 credits left until 2027-01-10.
- **Tests:** `tests/test_eleven.py`: the shares of the real config.
