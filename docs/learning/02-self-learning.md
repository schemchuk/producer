# Learning task 2: every way for the producer to learn by itself

Written finding of the learning month (spec F2, task T12), 2026-12-03. "By itself" means
without his time: on timers, inside the Claude subscription, at 0 EUR. It also means
without breaking what works: every lesson is a change to `knowledge/`, applied alone, kept
only when the full test suite passes, and undone by one command (F12, ADR 010).

## The ways

| # | Way | What it learns | Signal | Status |
|---|---|---|---|---|
| 1 | Market scan over time | Which niches and formats grow from zero, and whether the growth lasts | Cards re-read in their refresh window: views and subscribers per day, before and after | Running daily since 2026-12-03 (T11); the re-read compares a card with itself |
| 2 | Tuning the "fast from zero" rule | Thresholds that keep real growth and drop flukes | Share of kept channels that are still growing a month later | Lesson for `learn` (T16): thresholds live in `knowledge/market/`, tests pin the limits |
| 3 | Tuning the scan queries | Which queries bring cards, which bring nothing | Cards per 100 quota units, per query | Lesson for `learn` (T16): `knowledge/market/queries.yaml` |
| 4 | The training ground | What in a video keeps or loses viewers | Retention curves of Hivewood and the factory -> findings -> the director's plans | Running weekly (T06, T07, T08); learns once 5 curves per project exist |
| 5 | Checking its own findings | Whether a finding was right | The next videos after the director acted on a finding: did the moment improve? | Planned: findings already carry the rule id and the plan id, so the check is a join in the numbers cache |
| 6 | Tuning the quality detectors | Thresholds that point at real moments | Findings later confirmed vs not (way 5) | Lesson for `learn` (T16): `knowledge/quality/` |
| 7 | His answers | What he accepts | "так" / "ні" / silence on each proposal, with its parts | Recorded since T07 (`records/proposals.json`); read by `learn` |
| 8 | Its own channels | What actually earns | Own channel numbers vs the forecast in the proposal that started it | From the first own channel (postpilot stats, F6) |
| 9 | Past advice | Which actions on channels helped | Each logged action (title, cover, schedule) against the numbers before and after | From T15 (action log); undo already planned there |
| 10 | Rule changes outside | When the platform's rules move | YouTube's published rules and the API revision history (finding 1) | A session agent reads them before each legal check |
| 11 | Free yt-skills | Better prompts and checks written by others | New versions of the vendored skills | T17: each version pinned and checked the director's way before use |
| 12 | Its own failures | Where its runs break | Failed runs, refused messages, skipped files | Already logged by each run; `learn` reads the log |

## Ways turned down

- **A model's free memory** (notes the model keeps for itself): not testable, not reversible
  (ADR 010).
- **Learning from his words or style**: the producer's judgement on its own channels never
  reads the brain (CLAUDE.md, spec F8).
- **Paid courses, paid tools or paid data**: cost money, so only with his "так" (F6), and
  none is needed yet.
- **Copying other channels' videos to study them**: downloading breaks YouTube's terms;
  public numbers and titles through the API are enough.

## What follows

- Ways 1, 4 and 7 already run. Ways 2, 3, 6, 7 and 12 become the first lessons of `learn` (T16).
- Way 5 is the cheapest next gain for the training ground: a small task once a project
  has two rounds of findings.
- Ways 8 and 9 start with the first own channel, after his "так" on the first proposal.
