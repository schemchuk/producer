# 012 — Free models write words from public data, on trial; Claude stays the fallback

Status: accepted 2026-12-03 (his word: "приступай до т18")
## Context
Since 2026-12-03 his PC runs FreeLLMAPI (`~/freellmapi`, `127.0.0.1:3001`): one local,
OpenAI-compatible endpoint over the free tiers of many model providers. Every model call of
the producer goes through `claude -p` and spends his Claude subscription's limits. Some jobs
are bulk words from public data that the code checks anyway: the market cards' words
(`shows`, `made`, `tools`, `why`) are written from public YouTube titles, descriptions and
tags, and checked against `prompts/card.schema.json` and `card/v1`. He asked (2026-12-03)
to try free models on such work, the way Claude once directed Codex and reviewed it.
## Decision
- A second writer, `producer.freellm`, sends a job's prompt to the local FreeLLMAPI
  (`/v1/chat/completions`, model `auto`) and checks the answer against the same JSON schema
  as the `claude -p` job. The key is `FREELLMAPI_API_KEY` in `.env`.
- Only jobs listed in `knowledge/models.yaml` may use it, each marked `input: public`.
  The first and only one is `card`. A job not listed, or listed with any other input, is
  refused before sending (rules as code, ADR 009). Findings (his projects' numbers),
  proposals, lessons and anything from the brain or `producer-data` never go there: free
  tiers may train on what they receive.
- A batch that fails (server down, timeout, bad JSON, schema error) is written by
  `claude -p` as today, so the scan never stops. Each batch is logged in
  `records/models.json` of the data clone: job, model served, accepted or fallback, size.
- Trial until 2027-01-03 (end of the learning month). `producer models` reports batches,
  accepted share, models served and Claude calls saved; at the end Claude checks 10 random
  free-written cards against their data (one job), and the result goes to him as так / ні:
  keep, or switch the job back to `claude -p` (one line in `knowledge/models.yaml`).
- Code is still written by Claude Code. Free models write words only, never code in his
  repos.
## Why
Bulk words from public data are where a weaker model costs least and the subscription saves
most; the schema and the deterministic card rule already catch a bad answer, and the
fallback keeps the scan as good as today. A local router keeps the key and the provider
choice off the code.
## Alternatives
Free models write code under Claude's review: reviewing weak code costs nearly as much as
writing it, and the router may switch models mid-task. Point Claude Code itself at the
router: every session gets a weaker model. Leave everything on `claude -p`: no saving.
## Consequences
`knowledge/sources.yaml` gets a `freellmapi` entry (`http://127.0.0.1:3001/v1/`). The
architecture's "model calls only through `brain.claude`" gains this one exception. If the
trial keeps the job and another project wants the same, the writer moves into the brain's
runner (a proposal to him; the producer does not change the brain).
