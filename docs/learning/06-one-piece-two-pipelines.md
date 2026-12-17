# One piece, two pipelines (T47, 2026-12-17)

The same 90 s opening of history-en episode 1 made twice, by lemo-opuscar and by our director +
assembly. Wan was not tried: he has not taken the 5 free Comfy Cloud runs (offered as an answer
to `t47-pick`). Nothing was bought.

## The piece

The clockwise castle staircase myth: hook, question, first answer. Researched with `yt-research`
from two sources (Cook, *Spirals in Nature and Art*, 1903, public domain; James Wright, Triskele
Heritage, 2020, citing Neil Guy's survey), written with `yt-script`, fact-checked twice by an agent
that did not write it: round 1 found 5 OVERSTATED and 1 NOT IN SOURCE (the worst: in Cook's own
text the usual stair favours the attacker, so the script had his claim backwards); round 2 found
3 NOT IN SOURCE, all fixed; 0 CONTRADICTED. Files in the private repo `schemchuk/history-en`,
`research/ep001/` (brief, factcheck, script, sources).

## Measured

| | lemo-opuscar (Vintage Engraving Collage) | director + assembly |
|---|---|---|
| One-off setup | 144 s (`setup.sh deps voice music`, ~1 GB: Chromium, Kokoro, Whisper, samples) | none (installed) |
| Agent time | 61 min (one headless `claude -p`, 83 turns) | ~15 min: Kokoro TTS + speech check 169 s, director 2 runs (~3 min), 5 scenes drawn in code + word alignment + render 284 s (render 205 s) |
| Tokens | 153 735 out, 15.6 M cache read, 335 000 cache write; API equivalent 8.87 USD | not metered separately (inside this session) |
| Money | 0 (subscription) | 0 |
| Claude limit | the first try hit the 5-hour limit after 11 turns (10:44, the limit was already low); the rerun took a large share of the next window | small |
| File | 93.6 s, 1920x1080, 87 MB, music, captions, `CREDITS` | 100.8 s, 1920x1080, 13.5 MB, voice only |

## Watched (`/watch`, local frames)

- **lemo-opuscar:** a paper collage that builds itself: labels (1902, *The Shell of Leonardo*,
  James Wright, Theodore Andrea Cook), "usual / the attacker's way" wheel, a real map of England
  and Wales, a survey bar, a film strip, and a closing pull-back to the whole table as one poster.
  Captions at the bottom, small and clean; a quiet original score in D minor that changes at the
  twist. Weak: the first frame is an abstract teal and orange shape (the hook frame shows nothing
  yet); the captions are small for a phone.
- **assembly:** one still per paragraph, 12-25 s each; only the camera moves, and its crop cuts the
  labels at the edges ("clockwise, go…", "right hand fr…"). Three-line captions at the top cover
  the picture. No music, no sound effects (assembly makes them only through ElevenLabs credits). A
  viewer would most likely leave by 0:20-0:30.

## What it says about our own tools

- **Director:** no style for a calm narrated explainer in 16:9. `lively-comedy-long` let one
  narrator line make a 25 s shot (its 6 s cap gives way to the line), and put the payoff (the pins
  on the map) after the voice, 0.8-1.5 s at the very end. It also gave `overhead`, which assembly
  cannot render, until told `avoid`.
- **Assembly:** 16:9 long narrated renders with stills are still "after v1" in its tasks; word
  timings must spell the text verbatim, so a Whisper check needs a hand-written alignment step.
- These are written up as neighbours' tasks only if he picks the assembly path (`t47-pick`):
  with lemo-opuscar they would be work nobody needs (his word 2026-12-17: search for a ready
  solution before building one).

## Recommendation

lemo-opuscar for the picture and sound; the risk is the Claude limit: a 12 min video is about
eight of these openings, roughly 8 hours of agent time a week. Mitigation to test on episode 1:
one style kept as our own (`~/lemo-my-styles/`), reused scenes and the score between episodes,
and the long render split into parts across limit windows.
