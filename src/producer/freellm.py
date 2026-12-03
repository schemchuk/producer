"""Free models write the words of public jobs, on trial; Claude stays the fallback (T18, ADR 012).

`knowledge/models.yaml` lists the jobs a free model may write, each `input: public`. A listed
job goes first to the local FreeLLMAPI router (`FreeLLM`); its answer is checked against the
same schema as the `claude -p` job. A batch that fails is written by `claude -p`, so the
caller never sees the difference (`Writer`). Each batch is logged in `records/models.json`
of the data clone; an accepted free batch keeps its input under `records/model-inputs/`, so
the trial's end review can check the words against what the model was given.
"""

from __future__ import annotations

import json
import os
import random
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml
from brain.claude import Claude, ClaudeError, Job
from brain.telegram import load_env
from jsonschema import Draft202012Validator

from producer import bot, sources
from producer.config import REPO_ROOT
from producer.findings import Asker

MODELS = REPO_ROOT / "knowledge" / "models.yaml"
ENV_FILE = REPO_ROOT / ".env"
KEY_ENV = "FREELLMAPI_API_KEY"
API = "http://127.0.0.1:3001/v1/"
LOG = Path("records") / "models.json"
INPUTS = Path("records") / "model-inputs"
WRITERS = ("freellmapi", "claude")
REVIEW = Job("card-review", timeout=10 * 60)
DECISION = "models-card"  # the proposal id of the trial's end question
_FENCE = re.compile(r"^```[a-z]*\s*|\s*```$")


class ModelsError(Exception):
    """A job may not go to a free model, or `knowledge/models.yaml` is wrong."""


class FreeError(Exception):
    """The free model did not give a usable answer; the batch falls back to Claude."""


@dataclass(frozen=True)
class Models:
    trial_end: date
    review: int
    jobs: dict[str, str]  # job -> writer; every listed job is public input


def load(path: Path = MODELS) -> Models:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise ModelsError(f"{path}: cannot read: {error}") from error
    if not isinstance(doc, dict) or not isinstance(doc.get("trial_end"), date):
        raise ModelsError(f"{path}: needs a date 'trial_end'")
    review = doc.get("review")
    if not isinstance(review, int) or review < 1:
        raise ModelsError(f"{path}: 'review' must be a number above 0")
    jobs: dict[str, str] = {}
    for name, entry in (doc.get("jobs") or {}).items():
        if not isinstance(entry, dict) or entry.get("writer") not in WRITERS:
            raise ModelsError(f"{path}: job {name!r}: writer must be one of {WRITERS}")
        if entry.get("input") != "public":
            raise ModelsError(f"{path}: job {name!r}: only public input may go to a free model")
        jobs[str(name)] = entry["writer"]
    return Models(doc["trial_end"], review, jobs)


def load_key(path: Path = ENV_FILE, environ: Mapping[str, str] | None = None) -> str | None:
    env = os.environ if environ is None else environ
    return env.get(KEY_ENV) or load_env(path).get(KEY_ENV) or None


Post = Callable[[str, dict[str, Any], str, float], tuple[dict[str, Any], str]]


def http_post(
    url: str, body: dict[str, Any], key: str, timeout: float
) -> tuple[dict[str, Any], str]:
    """POST JSON to the router; the answer and the model that served it. Errors hide the key."""
    sources.check_url(url)  # refused before anything is sent (ADR 009)
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310
            served = urllib.parse.unquote(answer.headers.get("X-Routed-Via") or "?")
            return json.load(answer), served
    except urllib.error.HTTPError as error:
        raise FreeError(f"HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise FreeError(f"not reached ({getattr(error, 'reason', error)})") from None


@dataclass
class FreeLLM:
    """One chat call per batch to the local router; the answer checked like Claude's."""

    key: str | None
    claude: Claude  # reads the job's prompt and schema, the same files `claude -p` gets
    models: Models
    post: Post = http_post
    timeout: float = 180

    def ask(self, job: Job, task: str) -> tuple[dict[str, Any], str]:
        if self.models.jobs.get(job.name) != "freellmapi":
            raise ModelsError(f"job {job.name!r} is not listed for a free model: not sent")
        if not self.key:
            raise FreeError(f"{KEY_ENV} is not set")
        schema = self.claude.schema(job)
        system = (
            f"{self.claude.prompt(job).rstrip()}\n\nAnswer with one JSON object only, "
            f"valid against this JSON schema:\n{json.dumps(schema)}"
        )
        body = {
            "model": "auto",
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": task.strip()},
            ],
        }
        reply, served = self.post(f"{API}chat/completions", body, self.key, self.timeout)
        try:
            text = reply["choices"][0]["message"]["content"].strip()
            answer = json.loads(_FENCE.sub("", text))
        except (KeyError, IndexError, TypeError, AttributeError, json.JSONDecodeError):
            raise FreeError(f"{served}: no JSON in the answer") from None
        problems = [e.message for e in Draft202012Validator(schema).iter_errors(answer)]
        if not isinstance(answer, dict) or problems:
            raise FreeError(f"{served}: answer off the schema: {'; '.join(problems)[:200]}")
        return answer, served


def _ids(answer: dict[str, Any]) -> list[str]:
    return [
        str(item["id"])
        for value in answer.values()
        if isinstance(value, list)
        for item in value
        if isinstance(item, dict) and "id" in item
    ]


class Log:
    def __init__(self, data: Path) -> None:
        self.data = data

    def all(self) -> list[dict[str, Any]]:
        path = self.data / LOG
        if not path.exists():
            return []
        batches: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["batches"]
        return batches

    def add(self, entry: dict[str, Any], task: str | None = None) -> None:
        batches = self.all()
        if task is not None:
            name = INPUTS / f"{len(batches) + 1:05d}.md"
            (self.data / INPUTS).mkdir(parents=True, exist_ok=True)
            (self.data / name).write_text(task, encoding="utf-8")
            entry["input"] = str(name)
        batches.append(entry)
        (self.data / LOG).parent.mkdir(exist_ok=True)
        text = json.dumps({"batches": batches}, indent=2, ensure_ascii=False) + "\n"
        (self.data / LOG).write_text(text, encoding="utf-8")


def free_on(data: Path, models: Models, today: date) -> bool:
    """In the trial, or after it only with his "так" to the end-of-trial question."""
    if today <= models.trial_end:
        return True
    answer = bot.Store(data).all().get(DECISION)
    return answer is not None and answer.status == bot.YES


@dataclass
class Writer:
    """The producer's asker: the free model for listed jobs, `claude -p` for the rest."""

    data: Path
    claude: Claude
    free: FreeLLM
    now: Callable[[], datetime] = lambda: datetime.now(UTC)

    def ask(
        self, job: Job, task: str, check: Callable[[dict[str, Any]], None] | None = None
    ) -> dict[str, Any]:
        """The job's answer; `check` (the caller's own rule, raising ClaudeError) runs on both."""
        now = self.now()
        entry: dict[str, Any] = {
            "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "job": job.name,
            "chars": len(task),
        }
        listed = self.free.models.jobs.get(job.name) == "freellmapi"
        if listed and free_on(self.data, self.free.models, now.date()):
            try:
                answer, served = self.free.ask(job, task)
                if check:
                    check(answer)
            except (FreeError, ClaudeError) as error:
                entry |= {"writer": "claude", "outcome": "fallback", "reason": str(error)[:300]}
            else:
                entry |= {"writer": "free", "model": served, "outcome": "accepted"}
                Log(self.data).add(entry | {"ids": _ids(answer)}, task)
                return answer
        answer = self.claude.ask(job, task)
        if check:
            check(answer)
        if listed:
            entry.setdefault("writer", "claude")
            entry.setdefault("outcome", "claude")
            Log(self.data).add(entry)
        return answer


def writer(data: Path, claude: Claude) -> Writer:
    models = load()
    return Writer(data, claude, FreeLLM(load_key(), claude, models))


# the report and the trial's end


@dataclass(frozen=True)
class Report:
    batches: int
    accepted: int
    fallbacks: int
    models: list[tuple[str, int]]
    reasons: list[tuple[str, int]]


def report(data: Path) -> Report:
    log = [b for b in Log(data).all() if b["outcome"] in ("accepted", "fallback")]
    return Report(
        batches=len(log),
        accepted=sum(b["outcome"] == "accepted" for b in log),
        fallbacks=sum(b["outcome"] == "fallback" for b in log),
        models=Counter(b["model"] for b in log if "model" in b).most_common(),
        reasons=Counter(b["reason"].split(":")[0] for b in log if "reason" in b).most_common(5),
    )


def _sample(data: Path, size: int, seed: str) -> list[dict[str, Any]]:
    """Up to `size` random free-written cards: their input item and the words on the card."""
    from producer import scan

    pool: dict[str, dict[str, Any]] = {}
    for batch in Log(data).all():
        if batch.get("job") != "card" or batch["outcome"] != "accepted":
            continue
        text = (data / batch["input"]).read_text(encoding="utf-8")
        items = json.loads(text.split("```json", 1)[1].rsplit("```", 1)[0])
        for item in items:
            path = data / scan.FOLDER / f"{item['id']}.yaml"
            if item["id"] in batch["ids"] and path.exists():
                card = scan.load_card(path)
                pool[item["id"]] = {"input": item, "card": {k: card[k] for k in scan.WORDS}}
    ids = sorted(pool)
    random.Random(seed).shuffle(ids)
    return [pool[i] for i in ids[:size]]


def review(data: Path, asker: Asker, chat: bot.Chat, now: datetime) -> str | None:
    """After the trial: Claude checks sample cards, then "так / ні" to him. None if not due.

    Not due in the trial, once he was asked, or when no free batch was ever tried.
    """
    models = load()
    if now.date() <= models.trial_end or DECISION in bot.Store(data).all():
        return None
    if not report(data).batches:
        return None
    sample = _sample(data, models.review, models.trial_end.isoformat())
    r = report(data)
    lines = [
        f"Пробний термін безкоштовних моделей скінчився ({models.trial_end:%d.%m.%Y}).",
        f"Слова карток: партій {r.batches}, безкоштовні написали {r.accepted}, "
        f"Claude підхопив {r.fallbacks}.",
    ]
    if sample:
        task = f"## Cards\n\n```json\n{json.dumps(sample, indent=2, ensure_ascii=False)}\n```\n"
        verdicts = asker.ask(REVIEW, task)["cards"]
        good = sum(v["ok"] for v in verdicts)
        lines.append(f"Claude перевірив {len(verdicts)} випадкових карток: добрих {good}.")
        lines += [f"• {v['note']}" for v in verdicts if not v["ok"]][:5]
    else:
        lines.append("Карток від безкоштовних моделей немає, перевіряти нічого.")
    lines.append("Лишаю безкоштовні моделі на словах карток? «ні» або мовчання: знову Claude.")
    bot.send_proposal(chat, bot.Store(data), DECISION, "\n".join(lines), now)
    return "\n".join(lines)
