# STATUS

Handoff for the next session (updated 2026-12-27).

- **2026-12-27, Hivewood: why views fell, and what follows.** Until 2026-12-23 they did not fall:
  about 1 000 a reel, 99 % from the Shorts feed, viewers held better (28 -> 39 % do not swipe).
  026 had a weak start (21 %); 027 and 029 were 83-89 s and got 218 and 249: length is the
  likely cause, not proven (their curves come about 2026-12-29). Built there: T99 (week plan
  retried, `YouTube/` and `TikTok/` folders), T101 (the daily report is conclusions). **Owed:
  T100** (YouTube 20-30 s, TikTok 62-90 s), in a new window in Hivewood, before 2027-01-02.
  Check on 2026-12-28: `episodes/week-2026-W53.yaml` exists; the first long episode is 2027-01-03.

- **2026-12-25, T52: the evening report sees cycle stops and loses no evening.** Stops and
  failed releases that no longer come are left out; a run reads from where the last one
  stopped. It runs from the live clone (`~/.local/share/producer`), which must be level with
  `main`.

- **2026-12-25, T51: a calm evening report.** `producer fallbacks` names only what still stands
  (planned restarts, later successes and re-rendered reels are left out) and its first line says
  whether he is needed; an unsent report is retried. On his «розбери вечірні збої»: run
  `uv run producer fallbacks --dry-run`, read the journal, write the neighbour's task.

- **2026-12-24, Hearsay & Stone goes to Maestro (his word, ADR 016).** The producer keeps only the
  service part there: numbers, distance to money, quotas, buttons. history-en's N3 (pace check) is
  no longer owed. Hivewood is unchanged.

- **2026-12-23, Hivewood: free cast and places (his word and buttons).** Why the factory's
  heroes never came: the mix filled all 4 seats (Одарка always, 2 core, чорт/Гнідко 3 of 4,
  Гриць 4 of 6); 021-025 had only the old seven, 023-025 all in the хата. His word "зняти
  правила коли і хто появляється, дати режисеру повну свободу"; buttons: places rotate and new
  places are drawn by need. Hivewood #142 (spec 3.4, F37, F38, tasks T83-T85) merged; T85 asks
  him to pick the drawing engine first. 025 approved by him on the new preview (181).

- **2026-12-23, T50 done (#89) and 025 rebuilt by hand.** `producer fallbacks` reads the day's
  user journal of the studio's units and sends him one message per day (project, episode,
  first reason; nothing on a clean day); `producer-fallbacks.timer` daily 21:30, live clone on
  9353826. Neighbours closed theirs: assembly T24 (#46), Hivewood T82 (#141, bot restarted
  09:41). 025 rebuilt 09:50-09:57 with `hivewood build`: the director's new plan has English
  sounds, assembly path, 7 ElevenLabs sounds + music bed (277 credits), no failures,
  `hivewood check` all ok, 22.1 s. The old fallback video is the one in his preview (message
  180); the new one is in `out/025-20261223/video.mp4` and is what a "так" releases. Tonight's
  21:30 message will still name 025's morning fallbacks (true for the morning).

- **2026-12-23, Hivewood reels 023-025 rendered without assembly (his complaint).** Cause:
  Hivewood T76 (2026-12-20) dropped `--sounds` and told only its writers "English"; the
  director wrote shot `sound` in the script's Ukrainian; assembly's `sound_id` keeps
  `[a-z0-9]`, so the id was `''`, `check` refused and `assembly music` died on `KeyError: ''`.
  Each day fell back to Hivewood's own render, no music bed. Fixed: director T29 (#51, live
  clone on 031edde): English `sound` in the prompt and rule `sounds_english`. Open: assembly T24
  (clear refusal, no traceback; its own task, approved), Hivewood check of plan sounds, producer
  T50 (fallbacks reach him the same day). 025's video is the fallback one, no music.

- **2026-12-21, Hivewood: narrator, free lines, the factory's cast (his word, his "так").**
  Spec F32-F36, tasks T77-T81 pushed to Hivewood (efadc21), order T79, T77, T78, T80, T81.
  Free voices searched: HolosTTS new mixes + `tts_uk` (MIT code; model licence to check);
  KugelAudio too big (19 GB, 14 GB RAM), VoxCPM2 no Ukrainian. His words on Пилип in the brain.
  Open: Hivewood builds T79 first (prompt handed over), then his voice audition (T77).

- **2026-12-20, check of the producer (his "перевір свій проект").** main level with origin,
  no open PRs, 568 tests green, live clone on e09f2fc (only STATUS after it). Live timers:
  eleven (6 h; Hivewood 297 of 11 960 credits used), his-comments (daily, 0 new), weekly
  (Monday 09:30), bot running; learn/improve/findings/his-apply/scan stay frozen (ADR 015).
  **history-en:** ep001 public on Hearsay & Stone (`_siVw3kz7ck`, 778 s, his `h-ep001` 2026-12-19),
  its T11 (`hs stats`, `stats/v1.3`) and T12 (runbook) merged, three Shorts released for 12-21,
  12-23, 12-25. `producer money` now reads its stats: 0 hours so far, honestly, because the
  numbers are still public counters without watch time; Analytics rows come in a day or two.
  The quota file written into the live clone is now in `.gitignore`. Failed user units
  (myobsidian-notebooklm-updater, repo-safety-audit, traffic-snapshot) are not the studio's.

- **2026-12-18, H1 done: channel Hearsay & Stone opened** (`@HearsayStone`,
  `UCcMyG9WpkiXdGwqAjgrqF4Q`; he passed YouTube's face check). Banner, avatar, watermark from
  Piranesi's Colosseum (1760, public domain) with OFL fonts Cinzel and EB Garamond, in
  `~/Картинки/hearsay-and-stone/`; description, keywords, upload defaults (Education, English) set.
  postpilot#118 (N1: `lang = "en"` accounts, project `history-en`) and #119 (handle) merged with
  his `projects-ok`; `youtube-import-token --account youtube-hearsay` imported (channel checked),
  `check-tokens` quiet. `tiktok-hearsay` token stored too (consent as `@volodymyr.shemchuk`,
  handle checked, refresh until 2027-12-18). TikTok rebranded by his choice (button
  2026-12-18): name Hearsay & Stone, avatar H&S, English bio, handle kept; he deleted the factory
  reels there. TikTok link added on the YouTube channel. Open: TikTok app still sandbox (posts
  private/draft only), audit needed before history-en T10.

- **2026-12-18, history-en: gates 3 and 4 closed (`h7-arch`, `h8-tasks` так).** Fact found:
  postpilot reads only public releases, so releases go to a public repo
  `schemchuk/hearsay-and-stone` (ADR 004 there). **T48 done (#80):** history-en in
  `config/projects.toml` (`own`), `producer money` says "no stats export yet" until its T11;
  live clone on a08b59f. history-en T01 (Rust skeleton, PR history-en#1, CI green) waits for
  his `h9-t01-ci`. Open: N1 in postpilot (Hearsay & Stone accounts, `lang = "en"`, project
  `history-en`) before its T10; H1 he opens the channel.

- **2026-12-17, T47: one piece, two pipelines (`docs/learning/06-one-piece-two-pipelines.md`).**
  Episode 1 opening (clockwise staircase myth) researched, written, fact-checked twice (0
  contradicted). lemo-opuscar: 93.6 s, 61 min agent, 0 money, music and captions, much the better
  picture; the first try hit Claude's 5-hour limit. Director + assembly: 100.8 s, ~15 min, static
  stills, no music; assembly's 16:9 stills path is still "after v1", the director has no explainer
  style. Asked `t47-pick` (recommended lemo-opuscar); his pick (button 13:59 UTC): **lemo-opuscar**; on his word the first frame now shows the subject and captions are large, centred, whole (history-en 3e85664).
  **T46 repo:** private `schemchuk/history-en` at `~/VS_Code_projects/studio/history-en`, connected
  to the brain. **Gate 1 closed by his "так" (2026-12-17):** channel **Hearsay & Stone** (new
  brand channel, not shemchuk), Kokoro George, his button for the first 8. Next there: gate 2
  (spec); his codex connection pending (he says when). **His words 2026-12-17:** Rust for the own code of new
  projects; search for a ready solution (GitHub first) before building one. Both are studio-wide:
  both are now in the brain's `rules/process.md`.

- **2026-12-17, T46: history in English (his button), networks asked.** His `t46-niche`:
  history EN. His `t46-networks`: **YouTube shemchuk + TikTok `@volodymyr.shemchuk`** (FB/IG
  carry Плітківці UA, Threads/LinkedIn are his: not taken). `t46-repo` asked (new repo or a
  folder here). Plan (weekly
  10-15 min, 3-4 Shorts from each) and paper comparison (lemo-opuscar expected winner; Wan needs
  a GPU we lack; assembly has no assets for explainers) in
  `docs/learning/05-shemchuk-plan-and-pipelines.md`. Next: T47 (one 90 s piece on lemo-opuscar
  and assembly), the new project's gate 0 interview.

- **2026-12-17, T46 begun: the niche by outliers.** `/watch` installed (plugin watch@claude-video, local engine, captions only; yt-dlp and Deno added). 160 young channels, 3 941 videos (`docs/learning/04-niche-by-outliers.md`): history EN 24 of 29 channels with outliers, science EN/DE 28 of 41. Recommended history EN in 2D; asked him `producer ask t46-niche`. Open: his answer, the report of networks from postpilot, the production path on one piece.

- **2026-12-17, T45: analytics mode (his "так", ADR 015).** His word: the learning gives
  mostly zeros. Live: the producer's learn, improve, findings, his-apply, scan timers and
  `director-learn.timer` disabled; the factory's bot (`beekeeper-factory.service`) stopped and
  disabled, no release pending (last tag `reel/008`). `knowledge/market/ypp.yaml`: from
  2027-02-01 a new channel needs 8 000 h in 365 days or 20 M Shorts in 90 days, and Shorts pay
  only at 10 M+ in 90 days. `producer money` live: Hivewood 12 029 of 20 M Shorts (0.06 %),
  430 a day, "ніколи"; 0 long hours (its Sunday episode, Hivewood T68, first on 2026-12-27);
  the factory 105. The learning month closed early. Next: **T46**, shemchuk is the
  producer's channel; the report of networks to him; the niche by outliers.

- **2026-12-17, T44 done (#72): every request to him is a question with the answers that work
  (his word "нехай він чітко визначає питання і дає варіанти відповідей").** `bot.ask` /
  `producer ask ID "context\nquestion?" "answer" "answer" [--silence answer]`: 2-4 buttons,
  vague questions refused before sending; `producer asked` shows his answers. Launch steps go
  out as questions. Live clone on 77123cb, bot restarted; live check question `t44-check` sent
  08:5x, his answer pending (`producer asked t44-check`). Sessions ask him only with
  `producer ask` now. Neighbours' bots (Hivewood, factory, director, postpilot; brain via him)
  get the same rule by prompts handed over on 2026-12-17.

- **2026-12-15, T41 done (#68): money per view, not views (his word "аудиторія також має свою
  ціну").** Formats are ranked by estimated money a day (`knowledge/market/value.yaml`: RPM by
  country, Shorts or long, niche factor; research in `docs/learning/03-value-of-a-view.md`).
  Live dry run on 228 cards: science, sleep music, money lead; kids fall to 13th of 14; 106 of
  228 channels come from cheap-view countries (IN, PK, UA, NG). Live clone on 5f6189f; the
  next daily `producer learn` summary carries it. Open with him: a long monthly compilation for
  Hivewood (its Ukrainian Shorts are the cheapest views there are, ~0.02 USD per 1 000).

- **2026-12-15, T36 done (#63): findings reach the director before it learns.**
  `producer-findings.timer` daily 08:30 (`producer daily-findings`: numbers -> findings ->
  pushed, no message), enabled; live run 11:32: 7 findings in `findings/2026-12-15.json`, data
  commit 4fce5d1 pushed. The weekly report gains the block "Режисер" from the director's live
  clone (`[director] clone`): live today 5 lessons kept, lively-comedy 1 of 1 first answers,
  2 new wanted checks. All five wanted checks now have director tasks T24-T25 (director#40).
  To check: the director's run Wed 2026-12-16 09:15 reads the 08:30 findings; the block in the
  weekly report Mon 2026-12-21.

- **2026-12-15, the factory's first drawn release went out (his word "успішно пройшла
  публікація"):** 008 built drawn in DE and UA with no fallback, published on the German and
  the Ukrainian channels. Closed: factory T55 and T57 (#98), postpilot's "not verified live"
  of the Ukrainian files (#113). `beekeeper stats` run by hand 09:48: `producer numbers
  --project beekeeper` counts 008 `drawn` (public counters until Analytics answers), so T30's
  factory side is live. **His word on Колючка** (brain, two notes): no winter sleep; almost
  always in the open places (apiary, veranda, fair), in the background with no line, rarely
  indoors, a light snort and rustle when he comes near. Factory T59 (#98, merged, factory
  restarted): `beekeeper.hedgehog` stages him on the director's plan, new sound `hedgehog`.
  First seen in the next drawn release (009).

- **2026-12-14, T31 done: a change the project's checks refuse is blocked, not closed.** The
  item keeps its own `his-` action with status `blocked` (reason in `records/actions.json`), he
  gets one plain line (project, lever, the failing test, "задачу пишу сам", until when), and
  `producer-his-apply.timer` now runs daily 10:00, so the neighbour's fix lets it through within
  the plan's week. His "ні" and other refusals stay `refused`. A session that sees a `blocked`
  item (`his.blocked`, the unit's journal) writes the project's task (T28).
  **Improve, first day (records/improve.json):** 12:03 refused (1 failed test: the suite ran the
  live install, not the clone's code; fixed by #56 before the next run), 12:07 merged T35 (#57):
  5 files, all on `improve.ALLOWED`, CI green, live clone on 3d79238; live dry run: 15 of 221
  cards without a format (was 53), science enters the top three, as T35 accepts.

- **2026-12-14, T30 done (#52): views by look, classic against drawn.** `producer numbers` marks
  each video `drawn` or `classic`; the weekly report (and the month's working message) has one
  block per project: median and per-video views, average view %, engaged views, the count of
  each look, "not enough data" under 3 drawn, public-counter rows marked `*`. Hivewood goes by
  `drawn_since = 2026-12-11` in `config/projects.toml` (its plans came from the director before
  the switch too, so a plan id cannot tell); the factory by the plan id its export writes for
  drawn reels only. Live: Hivewood 10 classic (median 739) against 3 drawn (median 850; 014,
  015 public counters, so % and engaged rest on 013 alone); the factory 5 classic, 0 drawn
  until 008 (2026-12-15). Next weekly run Mon 2026-12-21 09:30 carries the block.

- **2026-12-14, the weekly growth plan was refused by the projects' own tests:** both items
  (`2026-12-14-hivewood` lever `loop`, brief loop-back; `2026-12-14-beekeeper` lever `length`
  35-50 -> 35-45) failed the projects' checks, nothing sent. Cause: their tests read the live
  `growth.yaml` (7 in Hivewood, 4 in the factory), so no lever could ever move. Fixed there:
  Hivewood T62 (#112), factory T58 (#96), tests read `tests/fixtures/growth.yaml`; each suite
  checked with every lever moved in range. Applied after: his-0004 (Hivewood #113), his-0005
  (factory #97), both live. Here: **T31** (a refusal by checks is retried, a plain message).

- **2026-12-13, Hivewood's morning report had no numbers (his word: no report of "unknown"):**
  YouTube Analytics answers a day 2-3 days late, the report asked only for yesterday, ignored the
  public counters and looked for `SHORTS` where YouTube answers `shorts`. Hivewood T60 (#110,
  merged, live 09:59): public counters for yesterday's episode, the channel's last answered day
  with its date, the 90-day goal (1 820 engaged Shorts views), no "даних немає" lines.
  Also found: 014 "Розумна колонка «Кума»" went to YouTube as "Плітківці · 12.12.2026" (its
  first sentence has 103 characters, postpilot fell back to the dated default). Hivewood T61
  (#111, merged): releases carry `title_de.txt`. 014's own title on YouTube: renaming a public
  video waits for his "так".

- **2026-12-12, Claude's limit and the fallback render (his word "створи нормальний цикл
  роботи"):** Hivewood's daily cycle rebuilt the day's reel every 15 minutes until release, each
  time with beats and the director on Claude (~40 builds a day). That drained the 5-hour limit
  (16:20-18:10 014 fell back to our render) and released a reel other than the approved one.
  Hivewood T59 (#108, merged, live 18:29): a reel is built once; only a fallback build gets
  assembly again, and only before the preview.
  **His word 18:49 "вмикай глобально на всім компі":** brain T20 (#29, ADR 014 there): when
  Claude is out of its limit or logged out, `brain.claude` sends the job to the local FreeLLMAPI,
  same schema; jobs with write or web tools still stop. Key in `~/.config/brain/freellmapi.env`;
  off switch `BRAIN_FREE_FALLBACK=0`; trace `~/.local/state/brain/fallback.jsonl`. Brain pin
  d27a319 merged in producer #48, director #35, Hivewood #109, factory #91; live clones and bots
  restarted, except the factory (its checkout is on `feat/T50-screens`, not ours).

- **2026-12-12, the factory gets the Hivewood look (his "так"):** factory M7 merged
  (schemchuk/beekeeper-ai-integrator#78: spec F8, ADR 013, T44-T56; T56 = views by channel id,
  `stats/v1.2`). Neighbours' tasks written (his word "пиши задачі підлеглим"): director T20 (a
  place per shot, `shotplan/v1.3`), assembly cycle 4 T21 (a scene per shot) and T22 (a flying
  hero). Here: **T30**, views by look (classic against drawn) in the weekly report. Pylyp's
  photo: ask him when factory T45 starts; it never enters git.

- **2026-12-11, publishing failure (his word "розберися ... прийми міри"):** Hivewood released
  013 on time (18:04 Berlin), but postpilot failed it on one GitHub read (17:39 UTC) on all four
  channels; his Retry waited for the hourly publish-projects; a manual run published YouTube
  `2jeXHOQJEiY`, Facebook, Instagram (TikTok draft). Measures: postpilot T37 (#108, merged: a GitHub
  blip holds the reel for the next run), postpilot T38 (#109: a Retry starts publish-projects at
  once; **workflow change, merge waits for his OK**), Hivewood T57 (#105, merged: a logged-out
  Claude reaches him in Telegram once a day). Claude Code was logged out 16:04-20:18; he logged in.

- **Done (2026-12-11, his word "працюй"): Hivewood's numbers are Плітківці's own.** The export
  wrote zeros because `channel==MINE` named the token's channel "shemchuk". Producer T29
  (`stats/v1.2`, #44), director copy (#33), Hivewood T56 (#103, #104): every Analytics query names
  the channel id, a refusal stops the export, with no Analytics row the totals are the public
  counters (`totals.source: public`). `producer numbers --project hivewood` shows 10 videos with
  real views (002: 465 ... 011: 360 public). Both his channels are brand channels of one Google
  account; a personal-mode OAuth client refuses a brand identity, but the existing token reads a
  channel by id. **His word 2026-12-11:** the channel the producer proposes will be a brand channel
  of that same account too (if YouTube allows; it does). Read it by id, never `MINE`; a launch
  step that needs a token must not assume a new consent.

- **Gate:** 1 closed ("так" 2026-12-01). 2 closed ("так" 2026-12-02, `docs/01-spec.md`).
  3 closed ("так" 2026-12-02, `docs/02-architecture.md`, ADR 001-010). 4 closed ("так"
  2026-12-03, `docs/03-tasks.md`, ADR 011).
- **Born from:** director session 2026-12-01 (see BRIEF.md, docs/studio-map.md).
- **Repo:** public, `schemchuk/producer`, at `~/VS_Code_projects/studio/team/producer`.
- **Done:** T01 (PR #2, 2026-12-03): skeleton, CLI, CI (ruff, mypy, pytest, gitleaks).
  The brain pin and its CI read token moved to T06, the first task that calls the brain.
- **Done:** T02 (PR #3, 2026-12-03): private `schemchuk/producer-data` (clone
  `~/.local/share/producer-data`), `config/projects.toml`, `producer projects`.
- **Done:** T03 (PR #4, 2026-12-03): `findings/v1` merged in the director (schemchuk/director#2,
  its ADR 010), copy in `schema/` pinned in `schema/README.md`, `producer.contracts`.
- **Done:** T04 (2026-12-03): `stats/v1` here (PR #5, date and date-time now checked);
  Hivewood's export is its T23 with his "так" (schemchuk/hivewood#38): `hivewood stats`
  and a daily run after its 08:00 report write `~/VS_Code_projects/hivewood/stats/`.
  Live files for 002 and 003 pass `producer.contracts`, both "not enough data" so far.
  The live Hivewood checkout pulled #38 and its service was restarted (his OK).
- **Done:** T05 (PR #6, 2026-12-03): `producer numbers [--project]` checks every `stats/v1`
  file, skips and names a bad one (exit 1), rebuilds `cache/numbers.sqlite` in the data
  clone (git-ignored there), joins videos to episode and plan by id. Live: 2 Hivewood videos.
- **Done:** T06 (PR #8, 2026-12-03): `producer findings [--project]`: four detectors in
  `knowledge/quality/` (early drop, boundary drop, rewatch, weak finish vs project median)
  point at beat / shot / line by id; `claude -p` via the pinned brain (dbffba6) writes only
  the hypothesis; `findings/<date>.json` in the data clone, checked against `findings/v1`.
  Under 5 curves: "not enough data" (Hivewood: 0 curves so far). `yt-retention` vendored.
  CI reads the brain with `BRAIN_READ_TOKEN` (fine-grained, read-only, his, 2026-12-03).
  `uv sync` locally fetches the brain over SSH via a git `insteadOf`.
- **Done:** T07 (PR #9, 2026-12-03): bot @studio_producer_bot (`producer bot`: owner only,
  так / ні, 7 days of silence = ні), `producer weekly` (numbers -> findings -> report, data
  clone committed and pushed). Live clone `~/.local/share/producer` with `.env`; units in
  `deploy/` (weekly timer Mondays 09:30). H1 done (token in `.env`).
- **Done:** T10 (PR #10, 2026-12-03): `producer.youtube` (search, channels, videos), answers
  cached in `cache/youtube.sqlite` of the data clone, units per Pacific quota day (scan up to
  8 000, own channels keep 2 000), `producer quota`. H4 done: key in `.env` of both clones,
  checked live (1 unit, repeat from cache).
- **Live (2026-12-03):** `producer-bot.service` active, `producer-weekly.timer` enabled
  (next Mon 09:30); first run by the service sent the report and pushed data 911b5f5.
- **Done:** H3 (2026-12-03): the factory has no YouTube channel of its own; postpilot posts its
  reels on his main channel "shemchuk". Read-only Analytics consent for that channel
  (`yt-analytics.readonly` only, Hivewood's H7 OAuth client) is in the factory's ignored `.env`
  (0600) as `YOUTUBE_ANALYTICS_*`. Checked live: top video is the factory's reel of 2026-11-27.
- **Done:** T09 (PR #11, 2026-12-03): `knowledge/sources.yaml` + `producer.sources` (a URL
  off the list is refused before sending; a test fails on any URL in the code not covered),
  `knowledge/market/fast-from-zero.yaml` + `producer.market`, contract `card/v1` (every
  number names a listed source), seven proposal parts + template, `producer.proposals`.
- **Done:** T08 (PR #12, 2026-12-03): the factory's T38 (schemchuk/beekeeper-ai-integrator#70,
  as its own task, his word "берися за T08"): `beekeeper stats` writes `stats/v1` for its
  Shorts on the main channel "shemchuk" (UCBitajaLEkWktRwP3-_3UfA), matched by title against
  the first line of `post_de.txt`, so his own videos stay out. `YOUTUBE_API_KEY` copied into
  the factory's `.env`. Live: 003, 004, 005 written, all pass `producer.contracts`; `producer
  numbers` reads 5 videos. Findings are judged per project (test).
- **Live (2026-12-03):** factory `beekeeper-stats.timer` enabled (daily 07:30 Berlin).
- **Done:** T11 (PR #13, 2026-12-03): `producer scan` (today's weekday slice of
  `knowledge/market/queries.yaml` -> search.list -> channels -> fast-from-zero -> `cards/`
  in the data clone, `card/v1`; `claude -p` writes only a new card's words), `producer cards`
  (statistics). First live run: 5 queries, 164 channels, 27 cards, 505 units (data e421a12).
- **Live (2026-12-03):** `producer-scan.timer` enabled, daily 10:30 (after the Pacific quota
  day starts); no Telegram message from it.
- **Note:** most channels set no `defaultLanguage`, so 25 of 27 cards have no language yet.
- **Done:** T12 (PR #14, 2026-12-03): learning month 2026-12-03 .. 2027-01-03 in
  `knowledge/learning.yaml` (a test refuses a shorter one); `producer.learning` lets only
  "working" and "request" messages out (a report or proposal is refused before sending);
  the weekly run sends a short "working" message in the month; `producer learning`.
  Written findings: `docs/learning/01-monitoring-sources.md`, `02-self-learning.md`.
  Live clone updated, bot restarted.
- **Optional for him:** apply for the Google Trends API alpha (finding 1); not a blocker.
- **Done:** T13 (PR #15, 2026-12-03): `producer gate` (`knowledge/gate.yaml`; own channels in
  `records/channels.yaml` of the data clone, a "так" to a `channel-*` proposal counts as a
  channel at once, an open one waits) and `producer propose [--dry-run]` (`claude -p` writes
  the words in Ukrainian, the code adds the example numbers from the cards; refused when a
  part is missing, examples are not 3-5 card channels, or the page is over 4 000 characters).
  Live: gate open; a dry run on 27 cards wrote a complete page (data 31585e6), nothing sent.
  The first real send is after the learning month (2027-01-03), by hand or a later timer.
- **Done:** T14 (PR #16, 2026-12-03): `producer launch <id> [--dry-run] [--done STEP]`, plan in
  `knowledge/launch/steps.yaml`: private `schemchuk/channel-<slug>` in `studio/channels/<slug>`
  (seeded, its gate 1 next), public `schemchuk/<slug>` (releases only), a postpilot PR (tap,
  1 a day, YouTube brand account); his steps (brain, brand channel, token, OK on the PR) go
  out one by one as "request" messages. Refused without "так". Progress in
  `records/launches/`. Live dry run on `channel-wild-survival-tales` (draft) prints 7 steps.
- **Done:** T15 (PR #17, 2026-12-03): `producer act <channel> <setting> <value> --why` changes
  one setting of an own channel (`records/settings/<channel>.yaml`, fields in
  `knowledge/grow/actions.yaml`), logs it in `records/actions.json`, reports it; `producer
  undo [id]` puts the old value back. A cost above 0 EUR or a legal doubt goes as так / ні
  and the bot does it right after his так (ні or silence drops it). `producer record` /
  `records`: `records/money/<project>.yaml` (costs by name, income, minutes) per project, in
  total, and `studio` for shared costs; the gate takes income from them. Live: bot restarted.
- **Open (later task):** the channel chain reads `records/settings/`; changes on YouTube itself
  (title or cover of a published video) need a write path through postpilot, built with the
  first channel. Income from postpilot is typed by `record` until postpilot exports it.
- **Done:** T16 (PR #18, 2026-12-03): `producer learn` (lessons to files `knowledge/learn.yaml`
  allows, each alone, full pytest, kept = commit with `Lesson:` trailer on `main` of the live
  clone, pushed; dropped / refused / undone logged in `records/lessons.json` of the data clone),
  `producer undo-lesson <id>` (git revert, tests must pass), `producer lessons`. First source:
  the scan's yield per query (`records/scan-log.json`, from today); a query with 4 runs and no
  kept channel is dropped, never below 21. Live clone updated; dry run: no lessons yet.
- **Done:** T17 (PR #19, 2026-12-03): `yt-viral`, `yt-audit`, `yt-research` vendored next to
  `yt-retention` (text + license only, utillayer v1.2.0 e0ac1e7); `producer skills` checks the
  lock (commit, license, hashes), refuses vendored code, flags network / shell / outside-write
  lines unless reviewed in the lock, and refuses a model `Job` that names tools. In CI via tests.
- **All tasks T01-T17 done.** Live clone push URL is SSH; `producer-learn.timer` enabled
  (next Mon 11:00).
- **Done:** T18 (PR #20, 2026-12-03, ADR 012 accepted): `knowledge/models.yaml` (card ->
  freellmapi, public input only, trial to 2027-01-03); `producer.freellm` asks the local
  FreeLLMAPI first, falls back to `claude -p` per batch (log `records/models.json`);
  `producer models [--review]`; the first weekly run after the trial asks him так / ні with
  Claude's check of 10 cards. Live clone updated.
- **Done (checked 2026-12-11):** `FREELLMAPI_API_KEY` stands in `.env` of both clones; `producer
  models`: 9 of 19 batches by the free model, the rest fell back to `claude -p`.
- **Done:** T19 (PR #22, 2026-12-04): `knowledge/his/levers.yaml` (Hivewood 17 levers,
  factory 15, five groups; place, range, `words: true` = brief only), `producer his levers`
  (places checked in the local checkouts, all found); `yt-package`, `yt-shorts`, `yt-script`,
  `yt-plan` vendored; `producer his audit [--project] [--dry-run]` (numbers + public data +
  yt guides -> one page per project, one lever; under 5 videos "not enough data", no model;
  no title text reaches the model or the page). New YouTube call `playlistItems.list`
  (1 unit) for Hivewood's own uploads. Live clone pulled.
- **Fixed (2026-12-04):** both `.env` files had lost `PRODUCER_BOT_TOKEN`,
  `PRODUCER_OWNER_CHAT_ID` and `YOUTUBE_API_KEY` (overwritten 2026-12-03 20:41, only
  `FREELLMAPI_API_KEY` left). He restored them; bot restarted. First live audit sent and
  kept (data ee1c926): both projects 3 videos, "not enough data" until 5.
- **Done:** T20 (2026-12-04): contract `stats/v1.1` (PR #23: optional likes, comments, shares,
  subscribers gained, `traffic` by `insightTrafficSourceType`, `packaging` title / cover version
  ids; `contracts` reads minors, `numbers` caches them, cache version 2). Exports: Hivewood
  T24 (schemchuk/hivewood#40, service restarted) and the factory T39
  (schemchuk/beekeeper-ai-integrator#72). Live: both write v1.1; the factory's first real
  numbers came through (SHORTS feed is nearly all views). No `packaging` yet: neither project
  keeps title / cover version ids until its growth levers task (our T22, T23).
- **Note:** Hivewood's live checkout commits content on `main` without pushing; #40 carried
  ten such commits (episodes 004, 005) and a refreshed `uv.lock` (the old one failed
  `uv lock --check`). Branch from `origin/main` there.
- **Done:** T21 (PR #24, 2026-12-04): `producer his plan [--project] [--dry-run]`; rules in
  `knowledge/his/plan.yaml` (average view %, hold at 10%, likes / comments per 100, Shorts feed
  share) pick at most one lever per project; a pick is held 14 days or 10 videos (first of the
  two) and nothing else of that project moves meanwhile; words levers only by a brief id from
  the rules, others only inside their range; `claude -p` (job `his-plan`) writes only the
  reason. Kept in `records/his/<date>.json` (item id `<date>-<project>`), a section at the end
  of the weekly report (Mondays 09:30). Config `note` per project reads its own weekly note
  (Hivewood's note, its T20, was only sent to Telegram; since its T25, schemchuk/hivewood#41,
  it is kept in `stats/notes/` and `note` points there; the factory has none). Live dry run: both "not enough data" (3 of 5).
- **Done:** T22 (2026-12-04): Hivewood's T26 (schemchuk/hivewood#42, his "так" to track D):
  `growth.yaml` at its root, read on every run: release time (09:00-22:00), length (8-60 s,
  10-30 today), virality weights and bar (his "так" still needed for a change), hero lean,
  hashtag count, briefs to its writer jobs (topics; hook, structure, ending, loop, title,
  cover, description). Today's values change no prompt or check; `hivewood validate` names a
  value out of range. `knowledge/his/levers.yaml` points Hivewood's levers there (release
  range now from 09:00, after the 08:00 preview; hashtags a count, not words); `producer his
  levers` finds every place. Live checkout pulled, service restarted, 005 validates.
- **Done:** T23 (2026-12-04): the factory's T40 (schemchuk/beekeeper-ai-integrator#73):
  `growth.yaml` at its root: release weekdays and time (06:00-22:00, reloaded every clock
  tick; a planned slot keeps its date), spoken length aim (15-60 s, 35-50 today; a new
  script's `target_length` must sit inside), cover hold, end-card hold, hashtag count (inside
  3-5), briefs to the script and edit jobs. `beekeeper growth` checks the ranges. The queue
  stays his, `factory/slots.yaml` stays state, the 3-90 s output contract stays postpilot's.
  `knowledge/his/levers.yaml` points the factory's levers there (`tags` is a count, not
  words); `producer his levers` finds every place. Live checkout pulled, factory restarted.
- **Done:** T24 (PR #28, 2026-12-04): `producer his apply [<plan-id>]` (no id: every open
  "change" item of the newest plan): a worktree of the project from `origin/main`, the
  lever's keys set in `growth.yaml` line by line (comments kept), the project's `checks`
  (`config/projects.toml`: `uv run --extra dev ...`, checked live in fresh worktrees:
  Hivewood 216 passed, factory 424 passed), PR with the numbers, green CI, squash merge, then
  the live checkout pulls `main` only when clean and on `main`. Logged `his-NNNN` in
  `records/actions.json`, reported; `producer undo his-N` = revert PR. A `his_ok` lever or a
  legal doubt waits for his "так". The plan reads a lever's `now` from the checkout.
  Live clone pulled and synced (7ea285d).
- **Note:** `producer-his-apply.timer` (Mondays 10:00) opens and merges PRs in Hivewood and the
  factory by itself once enabled; commands in `deploy/README.md`. No plan kept yet.
- **Done:** H7 (2026-12-04): postpilot's YouTube tokens re-consented with `youtube.upload` +
  `youtube.force-ssl` (desktop client, loopback + PKCE): `youtube-plitkivtsi` (channel
  UCN2eJhawT5VpakXUYizN_Kg, handle checked by the import) and `youtube` ("shemchuk",
  UCBitajaLEkWktRwP3-_3UfA, checked by `channels.list?mine` before the import). Both imported
  into postpilot's database; the tokens never left the consent process. Publishing keeps
  working (upload scope kept). Postpilot's runbook still says `youtube.upload` only: T25 there
  updates it.
- **Live (2026-12-04):** `producer-his-apply.timer` enabled and active (Mondays, after the
  weekly plan; first run 2026-12-07).
- **Done:** T25 (2026-12-04). Postpilot side done by its gates: ADR 029 (schemchuk/postpilot#100),
  T35a (#101, `edit/<id>` intake), T35b (#102, applied on YouTube, notice old -> new), #103
  (`edit` in the kinds of hivewood and beekeeper, his `projects-ok`). Hivewood side done: its
  T27 (schemchuk/hivewood#43): `hivewood repack <episode> --brief --reason` writes a request,
  the service's `repack` job writes title and post in his manner, he approves in Hivewood's
  bot, then `edit/<episode>-<n>` goes out; `--undo N` puts the old values back. Live checkout
  pulled, service restarted. Here: `producer his edit <project> <video> --brief "..."` runs the
  project's `edit` command (`config/projects.toml`) with the brief and the video's numbers,
  logs `his-NNNN` (field `edit`, new = the tag), reports; `producer undo his-N` asks for
  `--undo`. Not seen live yet: no edit ordered.
- **Factory side done:** its T41 (schemchuk/beekeeper-ai-integrator#74): `beekeeper repack`,
  the same way in German, he approves in the factory chat; its `beekeeper stats` now keeps a
  video found before, so a new title does not lose it. Live checkout pulled, service
  restarted; `edit` for beekeeper in `config/projects.toml`. T25 done; not seen live yet.
- **Done:** T26 (2026-12-04): `producer learn` judges each applied growth change of his
  projects once its window (14 days or 10 videos) is over: the rule's number before (plan
  item) vs inside the window (at least 3 videos, 5% margin, `knowledge/learn.yaml` `his:`).
  Helped: a value lever's `now` in `knowledge/his/levers.yaml` is a lesson (kept only when
  all tests pass); hurt: undone by a revert PR in the project; flat / unclear: stays.
  Verdicts in `records/his/judged.json` of the data clone, one per change; a failed undo is
  tried again next week. `--dry-run` judges and writes nothing. Live: no change applied yet.
- **Done:** H8 (2026-12-04, his "так"): replies to comments may be posted in his name,
  each only after his approval.
- **Done (2026-12-04):** postpilot T36a (#105, `reply/<id>` intake, migration 0029) and
  T36b (#106, posting: thread checks, text as written, Delete, Retry / Skip, 20 a day per
  project, migration 0030). Postpilot #107 (his `projects-ok`) merged: hivewood and
  beekeeper may send `reply` releases.
- **Done:** T27 (2026-12-04): Hivewood T28 (schemchuk/hivewood#44, `hivewood reply`) and
  the factory's T42 (schemchuk/beekeeper-ai-integrator#75, `beekeeper reply`): the project's
  own brain job writes his reply (the comment marked as data), he approves it in the
  project's bot, then `reply/<episode>-r<n>` goes to postpilot; both services restarted.
  Here: `yt-comment` vendored, `producer his comments [--project] [--dry-run]`: new
  top-level comments (`commentThreads.list`, 1 unit a video, cached 6 h) sorted by
  `claude -p` into question / correction / praise / bait, picks by
  `knowledge/his/comments.yaml` (bait never, at most 5 a project a run), each handed to the
  project's `reply` command (`config/projects.toml`) with the comment's id and text only;
  `records/his/comments.json` keeps id, video, group and tag, never text or author.
  Timer `producer-his-comments.timer` daily 19:00, enabled (first run today). Live dry run: 6 videos read, 0 comments
  (stats agree), so not seen end to end yet.
- **His projects (2026-12-04, his word):** full access to Hivewood and the beekeeper factory:
  video, script and everything promotion depends on are the producer's duty (spec F9,
  interview "Change 2026-12-04"); brain stays law for voice, words, world, heroes. Needs
  track D approved ("так" 2026-12-04): `docs/03-tasks.md` T19-T27, ADR 013-014, spec AC14.
- **Team plan:** `docs/team-plan.md`: brain, director, producer moved to `studio/team/`
  2026-12-02, postpilot 2026-12-03 (old paths are symlinks); brain `projects.toml` updated
  with his OK (brain 687d9ae).
- **Decided (2026-12-06, his "так"):** ElevenLabs Starter (about $6 a month, commercial
  licence) for sound effects and music. The work is assembly's (schemchuk/assembly#15: vendored
  `elevenlabs/skills` sound-effects + music, `assembly sfx`, `assembly music`, credits in the
  render record). Not bought yet (his word, 2026-12-06): monthly billing only, never yearly;
  buy when assembly#15 is ready for a published video, the producer asks him through the bot.
  Need more for a period: upgrade (starts at once, unused credits carry over) or a
  pay-as-you-go top-up (expires in 12 months); down again at the cycle end (rollover lost).
  Then `producer record studio <month> --cost elevenlabs=<EUR from the receipt>`.
- **Done (2026-12-09):** ElevenLabs API key `assembly` made by him (free plan; restricted to
  Sound Effects and Music, a credit limit set) and put in assembly's ignored `.env` as
  `ELEVENLABS_API_KEY` (0600). Checked: the API accepts it (a call outside its rights answers
  `missing_permissions`, as it should). Starter still not bought: monthly, when assembly#15 is
  ready on test files.
- **Decided (2026-12-06, his word):** the learning month stays to 2027-01-03; to discuss
  anything with him the producer writes through its bot.
- **Done (2026-12-09):** PR #33: `producer-scan.service` and `producer-weekly.service` retry
  hourly after a failed run (a run lost to Claude's weekly limit no longer waits for the next
  timer tick; `deploy/README.md`). PR #34: brain pin bumped to the commit with
  `ClaudeLimitError`. Shared agent rules pointer added to the docs (c1d6f01).
- **Live (2026-12-09):** `producer-bot.service` active; timers: scan daily 10:30, his-comments
  daily 19:00, weekly Mondays 09:30, his-apply Mondays 10:00, learn Mondays 11:00. No open PRs
  or issues. Not seen live yet: `his edit` / `repack` (no edit ordered), `his comments` end to
  end (0 comments so far), a trial edit in Hivewood (waits for his "так").
- **Done (2026-12-10):** Hivewood T39-T42 merged (drawn style switch, Опанас rig with walk,
  хата in four times of day). Tasks cut as drafts, each waiting for his "так" at its gate:
  assembly cycle 3 T12-T18 (schemchuk/assembly#31), director T17-T18 (schemchuk/director#28),
  Hivewood T51-T52 (schemchuk/hivewood#74).
- **Done (2026-12-11, checked in git and `systemctl`, not from logs):** no open PRs anywhere.
  Hivewood T43-T55 accepted by him; assembly cycle 3 (T12-T20) done, T18 merged (#40); director
  T19 done. Live clones of producer, assembly and director are on `main` of origin; the live
  Hivewood checkout pulled to `14cf602`. His words today: Starter bought, the work goes on the
  subscription (record the cost with `producer record studio <month> --cost elevenlabs=<EUR>`
  once he gives the receipt's number); the drawn look pleases him; a trial edit in Hivewood is
  a "так"; the backs of heroes' heads stay as drawn; fixing Hivewood's `.venv` is a "так" if it
  is still broken.
- **Fixed (2026-12-11):** `stats/v1` and `v1.1` refused a YouTube video id that begins with `-`
  or `_` (Hivewood's 011, `-1V_tyNcMS0`, was skipped by `producer numbers`): `video_id` now has
  its own pattern (`platform_id`); episode ids keep the strict one. `findings/v1` (the
  director's) has the same limit for `video_id`: a change there goes through the director first.
  `producer-his-comments.service` retries hourly (a DNS failure on 9 and 10 December lost its
  daily run); the factory's `beekeeper-stats` lost its run of 11 December the same way and
  needs the same retry in its own repo.
- **Done (2026-12-18, his word, T49, PR #86):** Hivewood and history-en use ElevenLabs,
  history-en first; nothing may fail from a quota. `producer eleven` (timer every 6 h, live)
  splits the month 60/30/10 (reserve for history-en) into
  `~/.local/share/producer/elevenlabs-quota.json`. At the start: 68 of 39 867 credits, all
  from assembly's test fixtures. Tasks written and merged: assembly T23 (honest credits,
  quota check, fallback instead of failure, assembly#44), Hivewood T73 (#127), history-en T13
  (#3); both consumers need assembly T23 first.
- **Done (2026-12-11, evening, his word):** ElevenLabs Starter recorded: `producer record studio
  2026-12 --cost elevenlabs=6` (6 EUR a month, monthly billing). The factory's stats export no
  longer relies on `After=network-online.target` (it does nothing in a user unit): it waits up to
  10 minutes for DNS before it starts (schemchuk/beekeeper-ai-integrator#77), the hourly retry
  stays behind it. The unit file is a symlink to the repo, so it is live.
- **Next step (2026-12-20):** after Analytics rows for ep001 arrive, `producer money` shows
  Hearsay & Stone's first watch hours; read retention of ep001 before ep002. Older: the first
  daily reel in the drawn style (Hivewood): watch for `render.fallback.txt`,
  then his look. The trial title edit (his "так") waits for his go on `producer his edit hivewood
  Knp9B_zDwk8` (008, lowest hold with a curve, 44.1%): the auto-mode classifier refused it
  once. Then the producer's own channel proposal after the learning month (2027-01-03).
