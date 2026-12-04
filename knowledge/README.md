# Knowledge

Plain files the producer's code reads: rules as code (ADR 009) keep their thresholds here,
so a change is a reviewed change visible in git. Lessons of the learning loop (ADR 010)
change only files here. Market finds themselves are private (`producer-data`, ADR 004).

| Path | What | Read by |
|---|---|---|
| [`sources.yaml`](sources.yaml) | The lawful source list: the only places data may come from, and what was refused | `producer.sources` |
| [`market/fast-from-zero.yaml`](market/fast-from-zero.yaml) | Which channels the market scan keeps | `producer.market` |
| [`market/queries.yaml`](market/queries.yaml) | What the daily scan asks YouTube, one weekday slice a day | `producer.scan` |
| [`proposals/`](proposals/) | The seven parts of a channel proposal (with the Ukrainian labels he reads) and its one-page template | `producer.proposals`, `producer.propose` |
| [`models.yaml`](models.yaml) | Which jobs a free model may write (public input only) and the trial's end; the rest is `claude -p` | `producer.freellm` |
| [`gate.yaml`](gate.yaml) | The monetization gate: when a new channel may be proposed (monetized, fallen) | `producer.gate` |
| [`grow/actions.yaml`](grow/actions.yaml) | Which settings of an own channel the producer changes alone, and when it asks first (money, legal doubt) | `producer.grow` |
| [`learning.yaml`](learning.yaml) | The learning month: only "working" and requests for him in Telegram until it ends | `producer.learning` |
| [`learn.yaml`](learn.yaml) | Which files a lesson of the learning loop may change, and the market lesson's limits | `producer.learn` |
| [`his/levers.yaml`](his/levers.yaml) | Every lever of his projects' promotion: where it lives, its range, whether it is only a brief to their writer job | `producer.levers` |
| [`his/audit.yaml`](his/audit.yaml) | The audit's minimum of videos, how many it reads, the page's length | `producer.audit` |
| [`his/plan.yaml`](his/plan.yaml) | The weekly plan's rules: numbers that pick a lever, its window, the briefs for words levers | `producer.plan` |
| [`quality/`](quality/) | Detectors of the training ground (retention curves) | `producer.quality` |

A market card is the contract `card/v1` ([`schema/card.v1.json`](../schema/card.v1.json)):
every number in it names its source from `sources.yaml` and the time it was read.
