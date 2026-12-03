# Team plan

Two things Volodymyr asked for on 2026-12-02: a `studio/team/` folder for the team's projects,
and a map of which skills each project uses. Neither replaces a project's own gates: the skills
below are input for each project's `docs/03-tasks.md`, written there when that project reaches
gate 4.

## 1. The `studio/team/` folder (moved 2026-12-02, postpilot 2026-12-03)

Done 2026-12-02: brain, director and producer moved with `mv`; the old paths
(`studio/director`, `studio/producer`, `~/VS_Code_projects/my_vision_of-_the_world`) are
symlinks to the new ones, so services, `.venv`s, open editors and other repos keep working.
Fixed: brain `projects.toml`, `~/.local/share/brain/.env` link, neighbour paths in the three
CLAUDE.md files, Claude Code memory copied to the new path names. Checked: brain tests
(194 passed), brain MCP search, brain-bot / hivewood / beekeeper services active.
Postpilot moved 2026-12-03 once free (last session ended 2026-12-02 22:22, no process in
it): `mv`, symlink `~/VS_Code_projects/postpilot`, Claude Code memory copied, neighbour paths
fixed, core tests passed. Its path in the brain's `projects.toml` is left to him: the
producer does not change the brain (his word, 2026-12-03); the symlink keeps it working. The symlinks go once nothing uses the old paths (Hivewood's
`brain.py` comment and VS Code workspaces still name them).

Target layout:

```
studio/team/
  brain/        dev clone of the brain (now ~/VS_Code_projects/my_vision_of-_the_world)
  postpilot/    now ~/VS_Code_projects/postpilot
  producer/     now studio/producer
  director/     now studio/director
  accountant/   not started
  assembly/     not started
```

The move is safe only when no agent session is open in any of these repos and nothing of
theirs is running. What a move would break, and how to fix each:

| What | Where it points now | Fix |
|---|---|---|
| Brain project list | `projects.toml` in the brain: paths of postpilot, director | Update paths, commit to the brain |
| Brain bot and hourly importer | `~/.local/share/brain` (the live clone) | Nothing: the live clone does not move |
| Claude Code memory per project | `~/.claude/projects/<path-as-name>/` | Copy each folder to its new name |
| Session history | `.remember/` inside each repo | Moves with the repo |
| Neighbour links in CLAUDE.md and docs | `../director`, `../../postpilot`, `../../hivewood` | Update in each repo, one docs commit each |
| Editor workspaces, shell history | old paths | Reopen from the new path |

Hivewood and beekeeper-ai-integrator are his own projects, not team members: they stay where they are.

**Who leads the team (his word, 2026-12-03):** every team project is written knowing it is
directed by the producer, and the order of building them follows the producer's needs.

Order on the day: check no session is open, move with `mv` (git does not care about the
folder's path), fix the table above, run each project's tests, then the brain's `rules` and
`search` once to prove the plugin still works.

## 2. Skills for each project

Installed on 2026-12-02 in `~/.claude/skills/`: the YouTube pack `utillayer/youtube-agent-skill`
v1.2.0 (MIT, Python standard library only, no network, no keys). Checked before installing:
no network calls, no shell calls, writes only to a file you name.

| Skill | What it does | Who uses it |
|---|---|---|
| `yt-viral` | ranks videos in a niche by how far they beat their channel's usual numbers | producer |
| `yt-audit` | audits a channel from its numbers | producer (its own channels) |
| `yt-plan` | weekly content plan | producer |
| `yt-retention` | matches retention drops to what was said at that second | producer finds, director learns |
| `yt-research` | cited brief from a primary source, independent fact check | producer, director |
| `yt-script` | script for the ear; scores the opening line | director |
| `yt-shorts` | finds Shorts inside a long video | director |
| `yt-edit` | raw transcript to a cut list, dead air | assembly |
| `yt-chapters` | chapters that YouTube renders | postpilot |
| `yt-package` | title against thumbnail | postpilot (producer checks) |
| `yt-seo` | description, tags, search | postpilot |
| `yt-comment` | comment replies | postpilot (only on the producer's channels) |
| `cinematic-director` (installed earlier) | shot list, blocking, keyframe prompts | director |
| `remotion-*` (installed earlier) | render video with Remotion | assembly |
| `earshot` (not installed) | sound effects and soundtracks made from words | assembly, maybe director |

On Hivewood and beekeeper-ai-integrator the brain is law: `yt-script` and `yt-comment` may check
and suggest, never write his heroes' lines or answer in his voice.

### Seeds for each project's tasks

These become tasks only in each project's own `docs/03-tasks.md`, at its gate 4, with his "так".

- **producer** (gate 2 next): a weekly scan of a niche with `yt-viral` on data from the YouTube
  Data API; an audit of each own channel with `yt-audit`; retention findings with
  `yt-retention`, handed to the director in the agreed format.
- **director** (tasks drafted, waiting for "так"): score each script's opening with
  `yt-script` as part of the automatic plan check; learn from `yt-retention` findings; use
  `cinematic-director` for shot lists.
- **assembly** (no interview yet): `remotion-*` for rendering, `yt-edit` for the cut list,
  `earshot` for sound once it passes a safety check.
- **postpilot**: `yt-package`, `yt-seo`, `yt-chapters` before each upload; `yt-comment` only
  on the producer's own channels.
- **accountant** (later): no skill from this pack.

### Earshot

`Leonxlnx/earshot`: a Python package with CPU sound models, an MCP server and two skills. It is
heavier than the YouTube pack (models, many dependencies), so it is checked and installed as
an assembly task, not now.
