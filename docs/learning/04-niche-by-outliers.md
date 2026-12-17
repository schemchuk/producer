# The niche for shemchuk by outliers (T46, 2026-12-17)

Analytics first (ADR 015): the niche for the producer's own channel is picked by what beats its
own channel's normal views among young channels, priced by `knowledge/market/value.yaml`, and
measured against `knowledge/market/ypp.yaml` (from 2027-02-01: 8 000 watch hours in 365 days).

## Method

1. YouTube Data API `search.list`: 23 queries in dear niches (16 English, 7 German), long
   videos only (`videoDuration` medium and long), published in the last 90 days, most viewed
   first. 4 626 units of the day's 10 000 (purpose `own`).
2. `channels.list` on the 1 360 channels behind them: 323 younger than 183 days.
3. Left out channels of cheap-view countries (IN, PK, BD, KR, BR, TR, UA, ...) and Indian
   languages; the 160 largest of the rest had their `/videos` tab read with `yt-dlp
   --flat-playlist` (40 newest each, public listing, no login).
4. `yt-viral`'s `swipe.py --min 3`: 3 941 videos, 174 channel groups. By niche (the query that
   found the channel): an outlier is a long video (3 min+) at 3x its channel's median or more,
   and at 30 000 views or more, so a channel of dead videos does not count.
5. `/watch` (bradautomates/claude-video 0.3.2, local engine, captions only, 8 frames of the
   first 6 minutes) on one outlier of each candidate.

## Result

| Niche | Young channels | With an outlier | Outlier videos | Median outlier |
|---|---|---|---|---|
| History (EN; ancient, medieval, wars) | 29 | 24 | 95 | 285 000 |
| Science, space, tech (EN 22, DE 19) | 41 | 28 | 96 | 185 000 |
| True stories, true crime (EN) | 12 | 12 | 60 | 293 000 |
| Psychology (EN, DE) | 26 | 18 | 84 | 112 500 |
| Money, business, economy | 25 | 14 | 49 | 91 000 |
| Engineering, how it's made | 16 | 11 | 46 | 137 500 |
| German science and space (part of the row above; 20 000+) | 19 | 7 | 17 | 79 000 (best per channel) |

Left out: true crime (niche factor ~0.7-0.9, limited ads, real victims), psychology (much of it
dating bait, low factor), money (half of its outliers speak to Indian audiences).

Watched:
- History: "Why Knights Stopped Using Shields" (Squire Explains, 2026-09-28, 2.5 M against a
  79 000 median), 9:24, flat 2D animation, manual captions, a second-person hook ("Imagine
  you're a knight ... no shield. You left it behind. On purpose.").
- Science/business: "Why No One Can Copy ASML?" (Tradeoff Layer, 2.6 M against 42 000), 12:36,
  AI-drawn 2D cartoon stills with voice-over, dubbed audio tracks.
- German sleep science: "Quantenphysik langsam und einfach erklärt (zum Einschlafen)"
  (Nachtwissen, 167 000 against 1 800), 2:56:27, AI stills of night rooms, slow calm voice.

## Distance to 8 000 hours

8 000 h in 365 days is 1 315 minutes of watch a day. Average view duration is assumed (no
channel of ours has one yet): 4.5 min for a 10-15 min history explainer, 4 min for a 10-13 min
science explainer, 20 min for a 1-3 h sleep video.

| Niche | Views of long videos a day | RPM (value.yaml, long x niche) | Money a day at that pace |
|---|---|---|---|
| History EN | ~290 | 2.5 (world mix) - 12.5 (US) | 0.7 - 3.6 USD |
| Science EN | ~330 | 4 - 20 | 1.3 - 6.6 USD |
| Science DE sleep | ~65 | ~14 (DE x science) | ~0.9 USD |

Money starts only after entry (1 000 subscribers too); the RPM are estimates, the channel's own
Analytics replace them as soon as it has them.

## Recommendation

History in English, 2D animation: the most young channels with outliers (24 of 29), the
largest median outlier, an education niche factor (2.5), and it fits the studio's drawn
pipeline (director + assembly). Long videos of 10-15 min as the base; Shorts cut from their
moments as the way in. Scripts researched from sources (`yt-research`) and written anew:
a swipe file gives the shape, never the video (inauthentic-content policy).

Asked him with `producer ask t46-niche` (2026-12-17).
