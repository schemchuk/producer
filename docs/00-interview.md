# 00 — Interview

Questions and Volodymyr's answers that define goals, constraints and scope.
Each round: max 5-6 questions, closed by a summary he confirms.

## Round 0 — intent before the interview (2026-12-01)

See BRIEF.md and docs/studio-map.md. In short: the producer watches YouTube for channels
that grow fast from zero and learns how they work, teaches the director, recommends new
channel projects, monitors and fixes the channels it created, and opens the next project
only when the previous channel is monetized and no earlier one has fallen below its level.

## Topics the interview must cover (not asked yet)

- **Monetization gate:** which program and threshold counts as "reached" (YouTube Partner
  Program and its tiers, other platforms?), and what "fell below the level" means
  (lost status, falling views, falling income?) and over what period.
- **The first channel:** the producer picks its first channel itself (Hivewood and the
  beekeeper factory are his world, not its channels). What must a recommendation for a new
  channel contain before he says "так"?
- **The legal limit:** how the producer proves a channel stays within the law (platform
  rules, copyright, AI labelling, advertising, tax) before launch and while it runs; who
  the channels' owner of record is.
- **Independence from the brain:** its judgement is free of the brain (the rules for coding
  agents do apply to building it, decided 2026-12-01). May the director, which learns from
  the producer, still be shared between its channels and his own projects?
- **Who decides:** the producer recommends; does he approve each new channel, or only
  spending? How far may the producer act alone when "fixing" a channel (titles, schedule,
  format, style choice for the director)?
- **What "watching YouTube" means:** which niches and languages, how a "fast-growing from
  zero" channel is defined, how often, and what is kept from each find.
- **Self-learning (a condition of its existence):** what it learns from (the market, its
  own channels' numbers, how its past recommendations turned out), how often, how a lesson
  is tested and rolled back, how he hears what it learned. Same guard as the director?
- **Link to the director:** what a finding looks like when handed to the director's learning.
- **Link to assembly and postpilot:** who owns platform numbers, who orders a render.
- **Accounting later:** what the producer must record now (costs, income per channel) so
  accounting can start without a rewrite.
- **Name and repo:** `producer`, public (`schemchuk/producer`), already decided.

## Round 1 (2026-12-01)

1. **Monetization gate.** Agreed: "reached" = accepted into the YouTube Partner Program with
   ad revenue (the lower tier without ads does not count). "Fell below" = lost partner status,
   or income below half of its best 3-month period for 3 months in a row. Views alone do not
   count.
2. **Who decides.** Agreed: his "так" for a new channel, any spending and anything with legal
   risk. Everything else (titles, schedule, format, style choice for the director, stopping a
   weak series) the producer does alone and reports in Telegram; he may roll back any action.
3. **A new-channel proposal.** Agreed, one page: niche and language; 3-5 channels grown from
   zero with their numbers; format and how we make it with our tools; path to monetization
   and its timeline; legal check (rights, AI label, platform rules); risks and how we differ;
   cost (0 EUR for now).
4. **Watching YouTube.** Agreed: "fast from zero" = channel under 6 months old with 10k
   subscribers or 1M views; any language, English first; a full scan weekly; a card per find
   (what, how made, tools, growth rate, why it works). Added by him: it also collects
   statistics and learns intensively for **at least one month** before the first proposal.
   During that month it sends him only short messages: that it is working, and when it needs
   him. After the month: a detailed report and the first channel proposal, then discussion.
5. **Owner of record.** He, as a private person in Germany. A company is founded only once
   there is steady income worthy of Germany.
   Added by him: the producer uses the whole studio chain (director -> assembly -> postpilot,
   up to publishing in social networks) and does not build its own copies: write once, reuse
   a hundred times.
6. **Director shared:** see round 2.

## Round 2 (2026-12-01)

6. **One director for all.** Yes: the same director serves his own projects and the
   producer's channels. No duplicate tools.
7. **Data on other channels.** Agreed: the official YouTube Data API (free quota), his key
   in `.env` when the task starts; no scraping against platform rules; our own channels'
   numbers from `postpilot`. Nothing criminal, ever. **First learning task of the producer:**
   find every possible monitoring source that breaks no law.
8. **Self-learning.** Agreed for now: weekly, three sources (market, our channels' numbers,
   how past recommendations turned out); a lesson changes only knowledge files, is kept only
   if all tests pass, rolls back with one command; a weekly short summary, during the
   learning month only "working". **Second learning task:** find every possible way for the
   producer to learn by itself.
9. **Findings for the director.** Agreed: the "how made" part of each finding card goes to
   a folder the director reads in its weekly learning; the format is agreed in the director
   repo, not changed from here.
10. **Records for accounting.** Agreed: per channel per month: costs, income (from
    `postpilot`), production time. Costs include neural networks and subscriptions.
    Open, for the accounting project: whether accounting may read his mailbox to find costs;
    he waits for a recommendation.
11. **Telegram.** He gives his personal bot.

## His additions before round 3 (2026-12-01)

He said the spec is too early. New intent, which changes BRIEF points 8-9:

- He is ready to hand **his own projects** to the producer, to lead them to success
  together with Claude. **The one condition: keep his authenticity.**
- In `studio/` the producer may create a folder for its own projects, once he allows it to
  start the first one.
- Maximum independence: projects are written with Claude by the rules for writing projects;
  he gets only the work that cannot be done without a human.

Open questions from this (round 3): which projects; how the brain-free judgement of BRIEF 8
fits the authenticity condition; write access to his repos; whether his projects count in the
one-channel-at-a-time gate; the folder and its repos; the list of human-only work.

## Round 3 (2026-12-01)

1. **His projects.** He hands over both Hivewood and the beekeeper factory. From now on he
   plans no new projects himself: new projects come only from the producer.
2. **Brain and authenticity.** Agreed, two modes. His projects: the brain is law (his words,
   world, heroes, style); the producer decides growth (schedule, formats, titles, covers,
   platforms) but never changes his voice or world; every piece passes an automatic
   authenticity check against the brain before publishing; in doubt, it asks him. The
   producer's own channels stay free of the brain.
3. **His repos.** Agreed: the producer may change code and content there, only by each
   repo's own rules and gates, through branches and PRs, one agent per checkout.
4. **His channels and the gate.** His channels live independently of monetization until he
   decides otherwise. Their own track; the producer may only improve them and does not
   answer for their monetization. The hard rules (one at a time, monetization gate) apply
   only to channels the producer creates.
5. **When it takes over his projects.** Only after it has created its own first channel, and
   only with his permission: it asks him, or waits for his direct instruction.
6. **Folder and human-only work.** Agreed: `studio/channels/`, one repo per channel, created
   after his "так" on the first proposal, private by default. He will advise on folder
   grouping later. The producer keeps a "human only" list (his "так / ні", accounts and keys
   in `.env`, identity and tax data, signatures and payments, his voice and face when a
   project needs them) and does everything else itself.

## Summary (confirmed "так", 2026-12-01; gate 1 closed)

1. The producer watches YouTube, learns, proposes, launches and grows channels to
   monetization. New studio projects come only from it.
2. Its channels: monetized = YPP with ads; fell = lost status or 3 months below half of the
   best 3-month income. Next channel only when the previous is monetized and none fell.
3. His projects (Hivewood, beekeeper): own track, independent of monetization; the producer
   only improves them, after its first own channel and with his permission or instruction.
4. Authenticity: on his projects the brain is law, automatic check before publishing, asks
   in doubt. Its own channels are free in theme, language and style.
5. Decisions: his "так" for a new channel, any spending, any legal risk; the rest alone,
   reported in Telegram, any action can be rolled back.
6. Law: official YouTube Data API only, no scraping against platform rules; owner of record
   is he, a private person in Germany.
7. Learning: one month of learning first (only "working" messages), then weekly from three
   sources; lessons kept only if tests pass, rolled back with one command.
8. Studio chain shared (director -> assembly -> postpilot), no copies; "how made" findings
   go to the director in a format agreed in its repo.
9. Accounting: per channel per month: costs, income, production time.
10. Independence: own projects in `studio/channels/`, one private repo per channel, built
    with Claude by the project rules; he does only "human only" work.

## Change (2026-12-03, his words in chat)

He corrected round 3, point 5 ("later" was his mistake). From now on the producer and the
team (director, assembly) work on Hivewood and the beekeeper factory, without waiting for
the producer's first own channel, but only to improve the quality of the videos, within the
limits already given to the director. The two projects are a training ground where the team
sharpens its craft of making video. Until he grants full access, the producer does not
answer for the growth of those channels.

Also 2026-12-03:
- **Numbers go to accounting.** Accounting may work with the numbers: it counts every
  project separately and can also work with all projects together. Details are settled at
  its own interview.
- **The team is led by the producer.** Every team project (director, assembly, postpilot,
  accounting) is written knowing it is directed by the producer, and the order in which the
  team is built follows the producer's needs.
- **Write access.** The producer may change every project except the brain (the director
  included). When something is needed in the brain, it contacts him. On Hivewood and the
  beekeeper factory the limits above still hold.

## Change (2026-12-04, his words in chat)

"Improving the videos" of Hivewood and the beekeeper factory meant not only the video but
also the script and everything the promotion on the platform depends on. This is allowed to
the producer and becomes its duty. Read with round 3, point 2, which stays: the brain is law
there. So the producer now answers for these channels' growth (script, schedule, formats,
titles, covers, descriptions, platforms) and may change all of it, but the voice, words,
world and heroes stay his: lines are written from the brain and pass the authenticity check.
Round 3, point 4 also stays: these channels do not count in the monetization gate.
