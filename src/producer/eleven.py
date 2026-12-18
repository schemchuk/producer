"""ElevenLabs credits: what the month has, what each project spent, what it has left (T49).

The account's total comes from ElevenLabs itself (`/v1/user/subscription`, and the spend by
product from `/v1/usage/character-stats`); a project's spend from the `*.gen.json` sidecars
assembly writes next to every generated sound (ADR 012 there), dated inside the period and
found under the project's folder. What the account spent and no project claims is shown as
"not by a project" (tests, the web app), never spread over the projects.

The quotas are shares of the month's credits (`config/elevenlabs.toml`); a part stays in
reserve, which only the project marked `first` may spend. The result is written to a quota
file (`eleven-quota/v1`) that assembly reads before it calls the API.

The key is read from the `.env` the config names and goes only into the request header.
"""

from __future__ import annotations

import json
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from producer import sources
from producer.config import REPO_ROOT

CONFIG = REPO_ROOT / "config" / "elevenlabs.toml"
API = "https://api.elevenlabs.io/v1/"
KEY_NAME = "ELEVENLABS_API_KEY"
CONTRACT = "eleven-quota/v1"
WARN_AT = 0.8  # a project past this part of its quota is named


class ElevenError(Exception):
    """The config, the key or the API failed; nothing was written."""


@dataclass(frozen=True)
class Share:
    name: str
    share: float  # percent
    root: Path
    first: bool = False


@dataclass(frozen=True)
class Settings:
    key: Path
    ledger: Path
    reserve: float  # percent
    projects: tuple[Share, ...]


@dataclass(frozen=True)
class Account:
    tier: str
    used: float
    limit: float
    period_start: datetime
    period_end: datetime
    by_product: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Line:
    name: str
    quota: float
    used: float
    calls: int
    left: float  # what it may still spend, the reserve included for the first project
    first: bool


@dataclass(frozen=True)
class Report:
    account: Account
    lines: tuple[Line, ...]
    reserve: float
    reserve_left: float
    not_by_project: float


def _expand(value: object, where: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ElevenError(f"{where} must be a path")
    return Path(value).expanduser()


def load(path: Path = CONFIG) -> Settings:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ElevenError(f"{path}: {error}") from error
    reserve = raw.get("reserve", 0)
    if not isinstance(reserve, int | float) or not 0 <= reserve < 100:
        raise ElevenError("reserve must be a percent from 0 to 99")
    projects: list[Share] = []
    for item in raw.get("project", []):
        name = item.get("name")
        share = item.get("share")
        if not isinstance(name, str) or not name:
            raise ElevenError("a project has no name")
        if not isinstance(share, int | float) or share <= 0:
            raise ElevenError(f"project {name!r}: share must be a positive percent")
        if any(p.name == name for p in projects):
            raise ElevenError(f"project {name!r} is listed twice")
        projects.append(
            Share(name, float(share), _expand(item.get("root"), f"{name} root"),
                  bool(item.get("first", False)))
        )  # fmt: skip
    total = sum(p.share for p in projects) + reserve
    if total > 100:
        raise ElevenError(f"shares and reserve make {total}%, more than 100%")
    if sum(p.first for p in projects) > 1:
        raise ElevenError("only one project may be first")
    return Settings(
        _expand(raw.get("key"), "key"), _expand(raw.get("ledger"), "ledger"), float(reserve),
        tuple(projects),
    )  # fmt: skip


def read_key(env: Path) -> str:
    try:
        text = env.read_text(encoding="utf-8")
    except OSError as error:
        raise ElevenError(f"no key file {env}") from error
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == KEY_NAME and value.strip():
            return value.strip().strip("'\"")
    raise ElevenError(f"{KEY_NAME} is not in {env}")


Fetch = Callable[[str], dict[str, Any]]


def fetcher(key: str) -> Fetch:
    def fetch(path: str) -> dict[str, Any]:
        try:
            sources.check_url(API + path)
        except sources.SourceError as error:
            raise ElevenError(str(error)) from None
        request = urllib.request.Request(API + path, headers={"xi-api-key": key})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                doc: dict[str, Any] = json.load(answer)
                return doc
        except urllib.error.HTTPError as error:
            # The body may echo the request; only the status leaves this function.
            where = path.split("?")[0]
            raise ElevenError(f"ElevenLabs answered {error.code} for {where}") from None
        except (urllib.error.URLError, TimeoutError) as error:
            raise ElevenError(f"ElevenLabs is not reachable: {error}") from None

    return fetch


def _month_before(moment: datetime) -> datetime:
    year, month = (moment.year, moment.month - 1) if moment.month > 1 else (moment.year - 1, 12)
    for day in (moment.day, 30, 29, 28):
        try:
            return moment.replace(year=year, month=month, day=day)
        except ValueError:
            continue
    raise AssertionError("unreachable")


def account(fetch: Fetch) -> Account:
    sub = fetch("user/subscription")
    end = datetime.fromtimestamp(int(sub["next_character_count_reset_unix"]), UTC)
    start = _month_before(end)
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    stats = fetch(
        f"usage/character-stats?start_unix={int(start.timestamp() * 1000)}"
        f"&end_unix={now_ms}&breakdown_type=product_type&aggregation_interval=day"
    )
    by_product = {k: float(sum(v)) for k, v in stats.get("usage", {}).items() if sum(v)}
    return Account(
        str(sub.get("tier", "?")), float(sub["character_count"]), float(sub["character_limit"]),
        start, end, by_product,
    )  # fmt: skip


def spent(root: Path, start: datetime, end: datetime) -> tuple[float, int]:
    """Credits and calls of the sidecars under ``root`` dated inside the period."""
    credits, calls = 0.0, 0
    if not root.is_dir():
        return credits, calls
    for path in root.rglob("*.gen.json"):
        if any(part in {"node_modules", ".git", ".venv", "target"} for part in path.parts):
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            made = datetime.fromisoformat(str(doc["date"]).replace("Z", "+00:00"))
            if made.tzinfo is None:
                made = made.replace(tzinfo=UTC)
            value = float(doc.get("credits", 0) or 0)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if start <= made < end:
            credits += value
            calls += 1
    return credits, calls


def report(settings: Settings, acc: Account) -> Report:
    reserve = acc.limit * settings.reserve / 100
    used = {p.name: spent(p.root, acc.period_start, acc.period_end) for p in settings.projects}
    overflow = 0.0  # what the first project spent past its own quota, taken from the reserve
    quotas = {p.name: acc.limit * p.share / 100 for p in settings.projects}
    for p in settings.projects:
        if p.first:
            overflow = max(0.0, used[p.name][0] - quotas[p.name])
    reserve_left = max(0.0, reserve - overflow)
    lines = []
    for p in settings.projects:
        own_left = max(0.0, quotas[p.name] - used[p.name][0])
        left = own_left + (reserve_left if p.first else 0.0)
        lines.append(Line(p.name, quotas[p.name], used[p.name][0], used[p.name][1], left, p.first))
    by_projects = sum(c for c, _ in used.values())
    return Report(acc, tuple(lines), reserve, reserve_left, max(0.0, acc.used - by_projects))


def text(rep: Report) -> list[str]:
    acc = rep.account
    out = [
        f"ElevenLabs {acc.tier}: {acc.used:,.0f} of {acc.limit:,.0f} credits"
        f" ({acc.used / acc.limit:.1%}), period {acc.period_start:%Y-%m-%d}"
        f" .. {acc.period_end:%Y-%m-%d}"
    ]
    if acc.by_product:
        out.append(
            "  by product: " + ", ".join(f"{k} {v:,.0f}" for k, v in sorted(acc.by_product.items()))
        )
    for line in rep.lines:
        mark = " (first: may take the reserve)" if line.first else ""
        warn = "  <- past 80% of its quota" if line.used >= WARN_AT * line.quota else ""
        out.append(
            f"  {line.name}: {line.used:,.0f} of {line.quota:,.0f} in {line.calls} call(s),"
            f" {line.left:,.0f} left{mark}{warn}"
        )
    out.append(f"  reserve: {rep.reserve_left:,.0f} of {rep.reserve:,.0f} left")
    out.append(f"  not by a project (tests, web app): {rep.not_by_project:,.0f}")
    return out


def ledger(rep: Report, settings: Settings, now: datetime) -> dict[str, Any]:
    roots = {p.name: str(p.root) for p in settings.projects}
    return {
        "contract": CONTRACT,
        "updated": now.isoformat(timespec="seconds"),
        "period_start": rep.account.period_start.isoformat(timespec="seconds"),
        "period_end": rep.account.period_end.isoformat(timespec="seconds"),
        "account_left": max(0.0, rep.account.limit - rep.account.used),
        "projects": {
            line.name: {
                "root": roots[line.name],
                "quota": round(line.quota, 1),
                "used": round(line.used, 1),
                "left": round(line.left, 1),
                "first": line.first,
            }
            for line in rep.lines
        },
    }


def write(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
