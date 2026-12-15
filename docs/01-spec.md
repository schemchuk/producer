# 01 — Spec

Status: confirmed by his "так" 2026-12-02 (gate 2 closed).

What the producer does and why. No technology here: that is gate 3.
Source: `BRIEF.md` and the confirmed summary in `docs/00-interview.md` (gate 1, 2026-12-01).

## Why

The studio can shoot (director) and publish (postpilot), but nobody decides what is worth
making, starts channels, and checks that they pay. The producer does: it studies what grows
on YouTube, proposes channels, launches and grows them to monetization, one at a time. From
now on new studio projects come only from the producer.

## Who uses it

- **Volodymyr**: gets short Telegram messages and proposals, answers "так / ні" (also by
  voice), does only the work that needs a human. He may roll back anything it does.
- **Director**: reads the producer's "how made" findings in its weekly learning.
- **Postpilot**: publishes for the producer's channels and gives back their numbers.
- **Accounting** (future project): works with the numbers, every project separately and all
  projects together; details at its own interview.
- **The whole team** (director, assembly, postpilot, accounting) is built to be directed by
  the producer, and is built in the order the producer needs it (his word, 2026-12-03).
  The producer may change any of these projects by their own rules and gates; never the
  brain (for the brain it goes to him).

## What it does

### F1. Watch the market

- A full scan of YouTube every week, any language, English first.
- It looks for channels grown fast from zero: younger than 6 months with 10k subscribers or
  1M views.
- Each find becomes a card: what the channel shows, how it is made, which tools, growth
  rate, why it works. Cards are kept and grow into statistics over time.
- Data on other channels comes only from lawful sources: the official YouTube Data API
  within its free quota, never scraping against platform rules.
- A channel is judged by the money it can make, not by its views (his word 2026-12-15:
  "аудиторія також має свою ціну"): views are priced by niche, the audience's country and
  Shorts or long, by `knowledge/market/value.yaml` (T41).

### F2. The learning month

- Before its first proposal it learns for at least one month: scans, cards, statistics.
- Its first two learning tasks: (1) find every monitoring source that breaks no law;
  (2) find every way for the producer to learn by itself. Both end as written findings.
- During the month he gets only short messages: that it is working, and when it needs him.
- At the end: a detailed report and the first channel proposal, then a discussion.

### F3. Feed the director

- The "how made" part of each card goes to a place the director reads in its weekly
  learning. The format is agreed in the director's repo (amended 2026-12-03: the producer
  may now change the director's repo too, by its gates).

### F4. Propose a new channel

- A proposal is one page: niche and language; 3-5 channels grown from zero with their
  numbers; the format and how we make it with our own tools; the path to monetization and
  its timeline, with what a view will be worth (audience, length, niche) and the money a
  month it may bring, as an estimate; a legal check (rights, AI label, platform rules); risks and how we differ;
  cost (0 EUR for now).
- Nothing starts without his "так". A "ні" or no answer means nothing starts.
- A new proposal may be sent only when the gate in F7 is open.

### F5. Launch a channel

- After his "так": a private code repo per channel under `studio/channels/`, built with
  Claude by his rules for projects (gates, tasks, PRs), and a public release repo that holds
  only finished, AI-labelled videos for postpilot (amended 2026-12-02, ADR 006).
- Production goes through the shared studio chain (director -> assembly -> postpilot, up to
  publishing in social networks). The producer builds no copies of these tools.
- Accounts, keys and identity steps go to his "human only" list (F10); everything else the
  producer does.

### F6. Grow and fix its channels

- It watches each of its channels with numbers from postpilot.
- Alone, without asking, it may change titles, covers, schedule, format, the director style,
  and stop a weak series. Each action is reported in Telegram and can be rolled back.
- It asks his "так" for anything that costs money or carries legal risk.

### F7. The monetization gate

- A channel is **monetized** when it is accepted into the YouTube Partner Program with ad
  revenue. The lower tier without ads does not count.
- A channel has **fallen** when it loses partner status, or when its income stays below
  half of its best 3-month period for 3 months in a row. Views alone do not count.
- The next channel may be proposed only when the previous one is monetized and none of the
  earlier ones has fallen. The gate applies only to the producer's own channels.

### F8. Stay within the law

- The one hard limit of its own channels: nothing may put him in legal trouble, criminal or
  civil (platform rules, copyright, AI labelling, advertising, tax law in Germany).
- A legal check is part of every proposal and is repeated while the channel runs; anything
  with a legal doubt waits for his "так".
- All AI-generated media is labelled as AI-generated.
- The owner of record is he, a private person in Germany. A company comes only with steady
  income; the records of F11 leave room for it.

### F9. His own projects (a separate track)

- Hivewood and the beekeeper factory are his. The brain is law there: nothing the team does
  changes his voice, words, world or heroes.
- **2026-12-03: a training ground for video quality.** The producer and the team
  (director, assembly) improve how the videos are made (direction, shots, pacing, editing,
  sound, rendering), within the limits given to the director: the project passes in its
  heroes, world and lines; the team keeps none of them and writes none of them. The
  producer reads the numbers of these videos to learn what makes a video better and hands
  that to the director.
- **Since 2026-12-04 (his word): full access, and its duty.** The producer answers for these
  channels' promotion and may change everything it depends on: the script (theme, hook,
  structure, length, beats, ending), schedule, formats, titles, covers, descriptions, tags
  and platforms. Still never his voice, words, world or heroes: the lines are written from
  the brain in each project's own way and pass the authenticity check (criterion 11). The
  work goes through each repo's own rules and gates, by branches and PRs. These channels
  still do not count in the monetization gate (F1).
- Every piece passes an automatic authenticity check against the brain before publishing;
  in doubt it asks him.
- Work in his repos goes only by each repo's own rules and gates, through branches and PRs,
  one agent per checkout.
- These projects live outside the monetization gate; the producer does not answer for their
  monetization.

### F10. Human-only work

- The producer keeps a "human only" list and does everything else itself. On the list: his
  "так / ні"; accounts and keys in `.env`; identity and tax data; signatures and payments;
  his voice and face when a project needs them.
- A manual step reaches him as one step with one direct link.

### F11. Records for accounting

- Per channel per month: costs (neural networks and subscriptions included), income (from
  postpilot), production time. Kept so the accounting project can start without a rewrite.
- Accounting may read these numbers for each project alone and for all projects together;
  the producer keeps them per project so both views work.

### F12. Learns by itself

- Weekly, from three sources: the market (F1), its own channels' numbers (F6), and how its
  past recommendations turned out.
- A lesson changes only knowledge files, is kept only if all tests pass, otherwise it is
  dropped and logged. Every lesson rolls back with one command.
- He gets a short weekly summary of what it learned; during the learning month only
  "working".
- Its judgement on its own channels is free of the brain (his words, world, style) and
  answers only to him.

### F13. Talks to him in Telegram

- Through his personal bot: short messages, reports, and proposals with "так / ні" buttons.
- Nothing waits on him except proposals and the human-only list.

## Acceptance criteria

1. A weekly scan run on real data produces cards for channels that meet the "fast from
   zero" rule, and none for channels that do not; every number on a card names its source.
2. No data comes from a source outside the lawful list of F2; a test fails if one is added.
3. During the learning month the only Telegram messages are "working" and requests for him.
4. A channel proposal missing any of the seven parts of F4 is not sent.
5. A proposal is blocked while the gate is closed: given a previous channel without ad
   revenue, or any channel that lost status or stayed 3 months below half its best 3-month
   income, the producer refuses to send a new one and says why.
6. A channel action of F6 (for example a title change) is done without asking, reported in
   Telegram, and undone by one command.
7. An action that costs money or carries legal doubt is not done until he presses "так".
8. Each card's "how made" part appears where the director reads it, in the format agreed
   in the director's repo.
9. A lesson that breaks an existing test does not take effect and is logged; a lesson that
   does take effect rolls back with one command.
10. The monthly record of each channel holds costs, income and production time.
11. On his projects a piece that fails the authenticity check is not published, and nothing
    the team did there changed his voice, words, world or heroes.
12. Nothing personal and nothing from the private brain is in the public repository.
13. On his projects (F9) every finding names the video, the moment and the beat
    or shot it points at, and holds no text of his lines (added 2026-12-03).
14. Every change the producer makes on his projects names the numbers it rests on, is
    reported in Telegram, is undone by one command, and leaves the words to the project's
    own brain jobs (added 2026-12-04).

## Non-goals

- Shooting, rendering and publishing: director, assembly and postpilot do that.
- Writing the lines of his heroes: the brain and his projects do that.
- Accounting itself, and whether accounting may read his mailbox: the accounting project.
- Platforms other than YouTube for monetization (the gate counts YPP only for now).
- Paid tools and APIs (only as a proposal to him: what, why, cost, benefit).

## Constraints

- Free: within the Claude subscription and the YouTube Data API free quota, for the next
  two months at least.
- Public repository `schemchuk/producer`: craft only. Channel repos are private by default.
- Built by the brain's gates; tests, CI, docs and decision records like a portfolio project.

## Open for gate 3 (architecture)

- Where and when the weekly scan and learning run (schedule, machine), and how the API
  quota is spent.
- How cards, statistics and knowledge files are stored, versioned and rolled back.
- How findings reach the director (with the director's agreed format).
- How numbers come from postpilot, and how the producer orders work from the director,
  assembly and postpilot.
- The authenticity check against the brain (likely shared with his projects).
- The Telegram bot and where its secret lives.
- Which installed skills (`yt-viral`, `yt-audit`, `yt-retention`, `yt-research`, ...) the
  producer uses, see `docs/team-plan.md`.
