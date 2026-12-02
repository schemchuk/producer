# 006 — A public release repo per channel; numbers from postpilot

Status: accepted 2026-12-02 (picked by him 2026-12-02)
## Context
Postpilot publishes only from public GitHub releases; the spec keeps channel repos private.
## Decision
Each channel: a private code repo under `studio/channels/` and a public release repo that
holds only finished, AI-labelled videos as releases by postpilot's publishing contract.
The channel is registered in postpilot by a PR with his OK. Own channels' numbers are read
from postpilot's stats store, read only.
## Why
Postpilot stays unchanged; nothing is public that would not be published anyway.
## Alternatives
Public channel repos: drops "private by default". Teaching postpilot private repos: a change
in another project and a wider token.
## Consequences
Spec F5 is amended. Two repos per channel, both created only with his OK.
