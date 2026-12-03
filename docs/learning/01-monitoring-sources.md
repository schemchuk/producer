# Learning task 1: every lawful monitoring source

Written finding of the learning month (spec F2, task T12), 2026-12-03. The code obeys
[`knowledge/sources.yaml`](../../knowledge/sources.yaml): a source not listed there is not
used, and a URL no entry covers is refused before a request is sent (criterion 2). This
page is the research behind that list. Anything it calls a candidate becomes a source
only through a reviewed change to the list, and only with its own task.

The test for every source: an official interface, or files a project of the studio writes
itself; terms that allow our use; nothing scraped, nothing resold, nothing shown publicly.

## In use

| Source | What it gives | Basis |
|---|---|---|
| YouTube Data API v3 (`youtube-data-api`) | Public data of any channel and video: search, channel age and totals, video totals and dates | Official API, our key, free quota, answers cached ([terms](https://developers.google.com/youtube/terms/api-services-terms-of-service), [policies](https://developers.google.com/youtube/terms/developer-policies)) |
| `stats/v1` exports (`stats-v1-exports`) | Views and retention curves of Hivewood's and the factory's own videos | Each project reads its own channel through the YouTube Analytics API with his read-only consent (ADR 011) |
| postpilot's stats store (`postpilot-stats`) | Numbers of the producer's own channels | Read only; starts with the first own channel (ADR 006) |

## Lawful candidates, not used yet

| Candidate | What it would add | What it needs | When |
|---|---|---|---|
| [YouTube Reporting API](https://developers.google.com/youtube/reporting) | Bulk daily CSVs for an own channel, including reach: thumbnail impressions and their click rate | His read-only consent per channel, like H3; kept 30-60 days by YouTube, so a daily pull | With the first own channel; click rate is what titles and covers (F6) need |
| YouTube Analytics API for own channels | Retention, traffic sources, audience of an own channel | Already used by the projects; for own channels through postpilot or the channel repo | With the first own channel |
| [Google Trends API (alpha)](https://developers.google.com/search/apis/trends) | Search interest for a niche over 5 years, by region: is a niche growing or fading | Alpha, by application only; Google reviews feedback in aggregate and gives no 1:1 support. He would apply with the use case | Apply during the month; a niche check in proposals (F4) if accepted |
| [Wikimedia Pageviews API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) | Daily views of Wikipedia articles: interest in a topic, in any language | Open API, data under CC0; needs a User-Agent with a contact, no key | A cheap second signal for a niche's language; take only if proposals need it |
| YouTube's own public texts: YPP rules, AI-content labels, the API [revision history](https://developers.google.com/youtube/terms/revision-history) | Changes in the rules the gate (F7) and the legal check (F4) depend on | Reading published pages, by a session agent, not by a timer | Before each proposal's legal check; the revision history has an official feed for this |

## Refused

| Looked at | Why not |
|---|---|
| Scraping youtube.com pages or its internal endpoints | YouTube's Terms of Service allow automated access only to public search engines or with YouTube's written permission (spec F1) |
| The public feed `youtube.com/feeds/videos.xml` | Not part of the API Services and not covered by their terms. Its use by automated readers is not clearly allowed, and the Data API already gives the same data |
| Third-party statistics sites and unofficial YouTube APIs | Their data is scraped from YouTube, so using it carries the same breach. A paid, licensed API may be proposed later, with his "так" for the cost |
| Scraping the Google Trends website or unofficial Trends libraries | Same reason; the official alpha API is the lawful way |
| YouTube Analytics of channels that are not ours | The API serves only channels whose owner gave consent |

## What follows

1. The list in `knowledge/sources.yaml` stays as it is: three sources. The refused rows
   above that were not there yet are added, so they are not tried again.
2. One step for him, when he wants it: apply for the Google Trends API alpha. Not a
   blocker; the scan works without it.
3. With the first own channel, the Reporting API gets its own task: reach and click rate
   are the numbers F6 grows on.
