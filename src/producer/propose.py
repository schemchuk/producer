"""Write a channel proposal and send it with "так / ні" (T13, spec F4, criteria 4 and 5).

Order of refusals, each before anything is sent: the gate (`producer.gate`) must be open;
`claude -p` writes the words from the market cards; the code adds the example channels'
numbers from their cards; a page missing any of the seven parts, naming fewer than 3 or
more than 5 card channels, or longer than one Telegram message is not sent. A dry run
writes the page to `proposals/` in the data clone and sends nothing (the learning month
refuses a real send in `bot.send_proposal`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from brain.claude import Job

from producer import bot, gate, learning, patterns, proposals, scan, value
from producer.config import Config
from producer.findings import Asker

JOB = Job("proposal", timeout=10 * 60)
FOLDER = Path("proposals")
MAX_CHARS = 4000  # one Telegram message: the closed proposal is edited in place
MAX_CARDS = 80  # the fastest cards go to the model
EXAMPLES = (3, 5)
FOOTER = "Відповідь кнопкою «так / ні»; 7 днів мовчання означають «ні»."


@dataclass
class Result:
    sent: bool = False
    refused: list[str] = field(default_factory=list)  # why nothing was sent
    page: str = ""
    path: Path | None = None
    proposal_id: str = ""


def worth(doc: dict[str, Any], settings: patterns.Settings, prices: value.Prices) -> float:
    """Estimated money a day of a card (T41): its country and length, and the cheapest niche
    among the formats it falls into (an estimate from below, never a hope)."""
    text = f"{doc.get('shows') or ''} {doc.get('made') or ''}".lower()
    ids = [f.id for f in settings.formats if re.search(f.match, text)]
    factor = min((prices.factor(i) for i in ids), default=1.0)
    return value.per_day(doc, patterns.length(doc, settings), prices) * factor


def _brief(doc: dict[str, Any]) -> dict[str, Any]:
    numbers = {k: v["value"] for k, v in doc["numbers"].items()}
    settings, prices = patterns.load(), value.load()
    return {
        "id": doc["channel"]["id"],
        "title": doc["channel"]["title"],
        "language": doc["channel"].get("language", ""),
        "country": doc["channel"].get("country", ""),
        "age_days": doc["rule"]["age_days"],
        "numbers": numbers,
        "length": patterns.length(doc, settings),
        "usd_per_day_estimate": round(worth(doc, settings, prices), 1),
        **{k: doc[k] for k in ("shows", "made", "tools", "why")},
    }


def pick(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The cards the model sees: those that earn most a day by estimate (T41), not the most
    viewed: a cheap audience's views must not crowd out the ones that pay."""
    settings, prices = patterns.load(), value.load()

    def key(doc: dict[str, Any]) -> tuple[float, float]:
        return worth(doc, settings, prices), doc["numbers"]["views_per_day"]["value"]

    ranked = sorted(docs, key=key, reverse=True)
    return ranked[:MAX_CARDS]


def task(docs: list[dict[str, Any]], today: str) -> str:
    items = [_brief(d) for d in docs]
    cards = json.dumps(items, indent=2, ensure_ascii=False)
    return f"Today: {today}\n\n## Market cards\n\n```json\n{cards}\n```\n"


def _count(value: float) -> str:
    return f"{value:,.0f}".replace(",", " ")


def example_lines(docs: list[dict[str, Any]]) -> list[str]:
    """One line per example channel, every number with its source and the day it was read."""
    lines = []
    for doc in docs:
        n = doc["numbers"]
        read = n["views"]["read_at"][:10]
        subs = (
            f"{_count(n['subscribers']['value'])} підписників"
            f" (+{_count(n['subscribers_per_day']['value'])}/день), "
            if "subscribers" in n
            else "підписники приховані, "
        )
        lines.append(
            f"- {doc['channel']['title']} youtube.com/channel/{doc['channel']['id']}: "
            f"{doc['rule']['age_days']} днів, {subs}{_count(n['views']['value'])} переглядів "
            f"(+{_count(n['views_per_day']['value'])}/день); {n['views']['source']}, {read}"
        )
    return lines


def render(answer: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> tuple[str, list[str]]:
    """The page he reads, and what is wrong with the examples (empty when nothing)."""
    labels = {p.id: p.label for p in proposals.load_parts()}
    problems: list[str] = []
    out = [f"Пропозиція каналу: {answer['name']}", ""]
    for part in labels:
        if part == "examples":
            examples = answer.get("examples") or {}
            ids = list(dict.fromkeys(examples.get("ids", [])))
            unknown = [i for i in ids if i not in by_id]
            if unknown:
                problems.append(f"examples name channels without a card: {', '.join(unknown)}")
            known = [by_id[i] for i in ids if i in by_id]
            low, high = EXAMPLES
            if not low <= len(known) <= high:
                problems.append(f"examples name {len(known)} card channel(s), need {low}-{high}")
            body = "\n".join([*example_lines(known), *([examples["note"]] if known else [])])
        else:
            body = answer.get(part) or ""
            body = " ".join(body.split())
        out += [f"## {labels[part]}", body, ""]
    return "\n".join(out).strip() + "\n", problems


def run(
    cfg: Config,
    asker: Asker,
    now: datetime,
    chat: bot.Chat | None = None,
    period: learning.Period | None = None,
) -> Result:
    """Check the gate, write the page, check it, and send it when `chat` is given."""
    result = Result()
    verdict = gate.check(cfg.data)
    if not verdict.open:
        result.refused = [f"the gate is closed: {why}" for why in verdict.reasons]
        return result
    docs = pick(scan.cards(cfg))
    if len(docs) < EXAMPLES[0]:
        result.refused = [f"only {len(docs)} market card(s), need at least {EXAMPLES[0]}"]
        return result
    answer = asker.ask(JOB, task(docs, now.date().isoformat()))
    page, problems = render(answer, {d["channel"]["id"]: d for d in docs})
    result.proposal_id = f"{gate.CHANNEL_PREFIX}{answer['slug']}"
    result.refused = [f"part missing or empty: {p}" for p in proposals.missing(page)]
    result.refused += problems
    page = f"{page}\n{FOOTER}\n"  # after the check: it must not fill an empty last part
    result.page = page
    if len(page) > MAX_CHARS:
        result.refused.append(f"page is {len(page)} characters, one page is {MAX_CHARS}")
    folder = cfg.data / FOLDER
    folder.mkdir(exist_ok=True)
    result.path = folder / f"{now:%Y-%m-%d}-{result.proposal_id}.md"
    result.path.write_text(page, encoding="utf-8")
    if result.refused or chat is None:
        return result
    bot.send_proposal(chat, bot.Store(cfg.data), result.proposal_id, page, now, period)
    result.sent = True
    return result
