# Studio map

What the studio has on 2026-12-01, so the producer's interview starts from facts. Update it
when a project is born, moves or changes its role.

## Layers

```
 brain        who we are: his words, his rules for agents        (private)
 producer     what to make, is it working, what next              (this repo, gate 1)
 director     how to shoot: script -> shotplan                    (schemchuk/director, gate 4)
 assembly     what to shoot with: shotplan -> video, per engine   (not started)
 postpilot    where to publish, platform numbers                  (exists)
 accounting   numbers: per project and all together               (later, own interview)
```

Content projects of his own world use these layers: Hivewood (cartoon reels, the first consumer of the
director), the beekeeper factory (automation showcase, action / ad style). Moving Hivewood, the beekeeper factory, postpilot and the brain into `studio/` was
cancelled by Volodymyr on 2026-12-01; they stay where they are. He will set a different task.

## Director (where it is)

- Turns one reel's script into a versioned, engine-agnostic `shotplan`; renders nothing.
- Scope now: short vertical cartoons, 10-60 s (Shorts, Reels, TikTok).
- An automatic, deterministic check blocks weak plans (everything in one frame, a line
  without its own shot, a silent payoff not shown); up to 3 rewrites, no human approval.
- A catalogue of styles: lively comedy and action / ad to start.
- Learns by itself weekly from two sources: our reels' platform numbers (traced to plans by
  plan id) and the internet. A lesson changes only knowledge files, is kept only if all
  tests pass, and can be rolled back with one command. The producer's findings would be a
  third source; the format is open.
- Installs free, openly licensed skills itself after a safety check; anything paid goes to
  him as a proposal.
- Its own Telegram bot for reports and "так / ні" proposals.
- Delivered as a live clone + CLI + Claude Code plugin, like the brain.
- Status: spec and architecture approved (ADRs 001-009), tasks T01-T15 drafted, waiting for
  his "так". Success is measured by platform numbers: retention, watch to the end, replays.

## Assembly

- Planned as its own project with its own interview, after director task T07.
- Input: a `shotplan` and the consumer's assets; output: a video. One adapter per engine,
  Remotion first (grown from Hivewood's renderer). Cost tracking of paid engines will live
  here.

## Producer (this repo)

Its tasks from BRIEF.md: watch YouTube for channels growing fast from zero and learn what
and how they make; feed the director; recommend new channel projects; monitor and fix the
channels it created; open the next project only when the previous channel is monetized and
no earlier channel has fallen below its level. Open: the link to `assembly`, the data
sources, and room for accounting.

Its own channels: any theme, any language; its judgement is independent of the brain and
answers only to him; the one hard limit is the law. It keeps learning by itself, like the director,
but in its own field (what makes channels grow and earn). Hivewood and the beekeeper factory are
his world and not its channels. Since 2026-12-03 they are the team's training ground for video
quality; since 2026-12-04 their script and promotion are the producer's duty too, with the
brain as law for voice, words, world and heroes.

## Studio-wide constraints

- The producer leads the team: director, assembly, postpilot and accounting are built to be
  directed by it, in the order it needs them (his word, 2026-12-03).
- The producer may change every project except the brain, by each project's own rules and
  gates; for the brain it goes to him.

- Free for now: within the Claude subscription; free engines for the next two months.
- No human approval of routine work; anything costing money waits for his "так".
- AI-generated media is labelled as AI-generated on every channel.
- Public repos hold craft only; the private brain's content never goes in.
