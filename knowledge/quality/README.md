# Quality detectors

Rules as code (ADR 009) for the training ground (spec F9). Each `*.yaml` here except
`settings.yaml` is one detector: `id` (the finding's `rule`), `detector` (the code in
`producer.quality` that runs it) and its thresholds. A detector decides whether a hit
exists; the model only writes the hypothesis for a hit (`prompts/hypothesis.md`).

Every hit points at the beat, shot or line of the video's timeline by id, never at a
line's text.
