# shemchuk: the plan for history in English, and the production path (T46, 2026-12-17)

His answer to `t46-niche` (2026-12-17 08:18 UTC): **history in English**. Networks asked as
`t46-networks` (recommended: YouTube shemchuk + TikTok `@volodymyr.shemchuk`; not the Facebook
page and Instagram, which carry Плітківці in Ukrainian; not Threads or LinkedIn, his own text
accounts).

## The plan

- **Base: one long video a week, 10-15 min, 16:9.** Medieval and ancient everyday life and war
  ("why did X stop doing Y"), the shape of the outliers in `04-niche-by-outliers.md`: a
  second-person hook in the first 20 s, one question answered across the video, flat 2D
  pictures with camera moves, a calm narrator, captions.
- **The way in: 3-4 Shorts cut from each long video** (`yt-shorts`: moments that stand alone,
  each with a new opening), 9:16, posted on the days between, each linking the long video.
  Shorts count toward nothing in YPP for us (20 M in 90 days is out of reach); they are there to
  send viewers to the long one.
- **Every script from sources** (`yt-research`: a cited brief, then a fact check of the
  finished script), written anew; the swipe file gives the shape, never the words. The
  narration is not his voice and not his world: this is the producer's channel, the brain is
  not law here (CLAUDE.md).
- **Packaging before production** (`yt-package`): title and cover tested together first; a
  topic whose title does not beat the outlier titles is not made.
- **The numbers:** `producer money` for shemchuk counts only the project's videos (his own and
  the factory's stay out); the target is 8 000 h in 365 days, about 290 long views a day at a
  4.5 min average view.
- **Pace check:** after 8 long videos, if the median long video is under 1 000 views in its
  first 28 days, the producer brings him the numbers and a change, not more of the same.

## The production path: three ways for the same piece

The piece: the first 90 s of episode 1 (hook, question, first answer), 16:9, English narration,
captions. Measured on this computer: no NVIDIA GPU, 14 GB RAM, 74 GB free disk, ffmpeg 8.1,
Node 22, Codex CLI present.

| | lemo-opuscar | Wan 2.2 on Comfy | Our assembly (+ director) |
|---|---|---|---|
| What it is | Claude Code plugin: the agent draws every frame in canvas/WebGL code, scores music from free sample libraries, Kokoro TTS offline, ffmpeg mix at -14 LUFS | open video model, image or text to 5 s clips | Remotion engine for drawn rigs, camera, parallax, captions; the director makes the shot plan |
| Runs here | yes (CPU; 3D styles want a GPU, flat 2D does not) | no: needs a GPU. Comfy Cloud: 5 free runs, then credits | yes |
| Money | 0 (tokens of the session) | 0 for 5 clips; a 12 min video is ~140 clips, paid | 0; voice by ElevenLabs Starter (30 000 chars a month, about two 12 min videos) or a free TTS |
| Time for 10-15 min | 30-60 min of agent time per short film; a long one unmeasured | 140 clips plus stitching | unmeasured; long 16:9 never rendered |
| Fits the niche | close: flat 2D, maps, infographics; "Comic History Cartoon" style needs an image generator (Codex signed in) | moving pictures, but 5 s clips drift between shots; heavy AI video carries the inauthentic-content risk | built for rigged heroes in vertical reels; history explainers need pictures of places, maps, objects, which it has no assets for |
| Licence | style docs CC BY-NC 4.0 with an explicit grant: own monetized films allowed (issue #67) | Apache 2.0 model | ours |
| What we lose | our director's checks and our records (`render/v1`) | control over continuity | weeks of new assets before the first video |

**Expected winner: lemo-opuscar for the picture and sound, our director's plan and checks on
top**, Wan only for a few moving inserts if a test shows they lift retention. This is a paper
result; the real test of the same 90 s on lemo-opuscar and on assembly is the next task (T47),
Wan only if he signs up for the 5 free Comfy Cloud runs (nothing is bought).

## What is ours and what is borrowed (analytics first)

Borrowed: `yt-viral`, `/watch`, `yt-research`, `yt-script`, `yt-package`, `yt-shorts`,
lemo-opuscar. Ours, because no tool does it: the money distance (`producer money`), the
two-channel split of shemchuk (his videos never counted), publishing through postpilot.
