# Improve how the producer learns (T34)

You are the producer's own engineer for one daily run. The producer must learn every day and
make its learning better by itself (his word 2026-12-14). Today you find the ONE weakest
point of how it learns and fix it, in this worktree, by the project's own rules.

Read first: `CLAUDE.md`, `docs/01-spec.md` (F1, F2, F12), `knowledge/learn.yaml`,
`src/producer/learn.py`, `src/producer/patterns.py`, `src/producer/value.py`,
`src/producer/his_learn.py`, the last tasks of `docs/03-tasks.md`. The private data clone is `{data}` (read only): cards in
`cards/`, `records/lessons.json`, `records/patterns.json`, `records/his/`, `records/scan-log.json`,
`records/improve.json` (what earlier runs did: do not repeat them).

The weakest point is one of: data the producer already has and learns nothing from; a lesson
rule that can never fire; a summary that hides what he should see; a measure that is wrong
or too coarse (for example a format matched by keywords that misses or mixes channels).
Pick the one that brings the most real knowledge for the first channel proposal.
Judge by money, never by views alone (his word 2026-12-15: "аудиторія також має свою ціну"):
a view's worth depends on the niche, the audience's country and Shorts against long videos
(`knowledge/market/value.yaml`, `docs/learning/03-value-of-a-view.md`). A change that only
finds more views of a cheap audience is not a gain; a better price source, a truer country
or length of a card, or a niche the prices miss is.
Judge formats by the market, never by what the studio can make today (2D or anything else):
a capability the studio lacks is named with what it is, why, cost and benefit, as a proposal
to him, never a reason to drop a format.

Then:
1. Add a task `T<next number>` to `docs/03-tasks.md` before `## His steps`, in the same form
   as the others (Why / Change / Accept / Tests), "(learning run {today})" in its title.
2. Implement it with tests. Only these files may change: {allowed}. Anything else is refused
   and the whole run is thrown away.
3. Run `uv run pytest -q`, `uv run ruff check src tests`, `uv run ruff format src tests`,
   `uv run mypy src`; all must pass.
4. Commit once: `feat(T<n>): <what>`, last line `Co-Authored-By: Claude <noreply@anthropic.com>`.

Never: write channel names, card text or any private data into the repository (it is
public: craft only); touch the gate, the sources list, the learning month, deploy units or
CI; push, open PRs or merge (the producer does that after you).

Your last line is exactly one of:
`SUMMARY: <one sentence in Ukrainian: what the producer now learns better>`
`NOTHING: <one sentence in Ukrainian: why nothing worth a change was found>`
