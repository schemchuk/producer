# Deploy

The producer runs from its live clone `~/.local/share/producer` (ADR 002), never from the
working checkout. Units are linked from here into `~/.config/systemd/user/`.

**Frozen 2026-12-17 (T45, ADR 015, his "так"):** `producer-learn`, `producer-improve`,
`producer-findings`, `producer-his-apply` and `producer-scan` timers are disabled, and the
director's `director-learn.timer` with them. They produced no kept lesson in two weeks. Do not
link or enable them again without his word; the units stay here so the change is one command.
Running: `producer-bot`, `producer-weekly` (now opens with "Відстань до грошей", `producer
money`), `producer-his-comments`, `producer-eleven`, `producer-fallbacks`.

- `producer-bot.service`: the bot "продюсер", long polling, owner only (ADR 008).
- `producer-eleven.timer` + `.service`: every 6 hours (T49), `producer eleven` = ElevenLabs
  credits per project, quota file `~/.local/share/producer/elevenlabs-quota.json` for assembly;
  a failed read keeps the old file.
- `producer-fallbacks.timer` + `.service`: daily 21:30 (T50), `producer fallbacks` = today's
  user journal of the studio's units (hivewood, producer, director, assembly, postpilot,
  beekeeper, history-en) -> fallbacks and refusals (render fallback, no music bed, plan sounds
  we cannot play, a failed unit) -> one Telegram message per day naming project, episode and
  the first reason; nothing on a clean day. Planned restarts ("code changed", status 3) and
  what worked later that day are left out, the first line says whether anything is needed from
  him, and a report not sent is retried every 10 minutes (T51). A run reads from where the last
  sent one stopped (`fallbacks-through.txt`, at most 7 days back), so nothing after 21:30 is
  lost; Hivewood's cycle stops and failed releases are named while they still come (T52).
  `--day` and `--dry-run` for a look by hand.
- `producer-weekly.timer` + `.service`: Mondays 09:30, `producer weekly` = numbers ->
  findings -> a short Telegram report; a missed run happens at the next boot.
- `producer-findings.timer` + `.service`: daily 08:30 (T36), `producer daily-findings` =
  numbers -> findings -> `findings/<date>.json` committed and pushed to the data repo, so the
  director reads them when it learns at 09:15. No message; a failure goes to the journal.
  The weekly report ends with the block "Режисер" read from the director's live clone
  (`[director] clone` in `config/projects.toml`): lessons kept, dropped and rolled back, the
  first-answer pass rate, new wanted checks (each becomes a director task, T28).
- `producer-scan.timer` + `.service`: daily 10:30 (just after midnight Pacific, when the
  YouTube quota day starts), `producer scan` = today's slice of the queries -> channels ->
  the fast-from-zero rule -> `cards/` in the data clone, committed and pushed. No message.
  `producer-scan.service` and `producer-weekly.service` restart on failure every hour (6 times a
  day at most), so a run lost to Claude's weekly limit is redone once the limit resets.
- `producer-learn.timer` + `.service`: daily 11:00 (T34), `producer learn` = lessons to
  `knowledge/` of this clone, each alone, kept (committed to `main` and pushed) only when the
  full test suite passes, plus the market's formats (T33); the log goes to
  `records/lessons.json` in the data clone. A Telegram message on Mondays and on days
  something changed ("working" in the learning month). `producer undo-lesson <id>` reverts one.
  The clone must stay clean: a lesson run refuses to start on local changes.
- `producer-improve.timer` + `.service`: daily 12:00 (T34), `producer improve` = Claude Code,
  headless in a fresh clone, finds the weakest point of the learning and commits one task with
  code and tests; the producer keeps it only if it touches the learning's own files, the tests
  pass and CI is green, then merges it and pulls this clone. One line to him every day. The log
  goes to `records/improve.json`.
- `producer-his-apply.timer` + `.service`: Mondays 10:00, after the weekly plan:
  `producer his apply` = each open "change" item of the newest plan becomes a PR in the
  project's repo (worktree from `origin/main`, the project's `checks` from
  `config/projects.toml`, green CI, squash merge), then the live checkout pulls `main` when it
  is clean. A lever the project guards waits for his "так". `producer undo his-<n>` reverts.
  Daily since T31: on Monday it applies the new plan; a change the project's own checks or CI
  refused is `blocked` (one plain line to him, the reason in `records/actions.json`) and is
  tried again each day of its plan's week, so the neighbour's fix lets it through. His "ні"
  is never tried again.
- `producer-his-comments.timer` + `.service`: daily 19:00, `producer his comments` = new
  comments of his projects sorted (yt-comment), the picks handed to each project's `reply`
  command; he approves every reply in the project's bot. One Telegram message only when
  something was asked or refused. The log goes to `records/his/comments.json`. A run lost to a
  network failure is tried again hourly, at most 6 times a day.

Install or update (the brain package is fetched over SSH):

```sh
git clone https://github.com/schemchuk/producer ~/.local/share/producer   # first time
git -C ~/.local/share/producer pull
cp .env ~/.local/share/producer/.env                                       # first time
git -C ~/.local/share/producer remote set-url --push origin \
  git@github.com:schemchuk/producer.git                                    # lessons push over SSH
cd ~/.local/share/producer && GIT_CONFIG_COUNT=1 \
  GIT_CONFIG_KEY_0=url.git@github.com:schemchuk/brain.insteadOf \
  GIT_CONFIG_VALUE_0=https://github.com/schemchuk/brain uv sync --locked
for u in producer-bot.service producer-weekly.service producer-weekly.timer \
         producer-findings.service producer-findings.timer \
         producer-scan.service producer-scan.timer producer-learn.service producer-learn.timer \
         producer-his-apply.service producer-his-apply.timer \
         producer-his-comments.service producer-his-comments.timer; do
  ln -sf ~/.local/share/producer/deploy/$u ~/.config/systemd/user/$u; done
systemctl --user daemon-reload
systemctl --user enable --now producer-bot.service producer-weekly.timer producer-scan.timer \
  producer-findings.timer \
  producer-learn.timer producer-his-apply.timer producer-his-comments.timer
systemctl --user restart producer-bot.service                              # after an update
```
