"""Monthly records for accounting (T15, spec F11, criterion 10).

One file per project in the data clone, `records/money/<project>.yaml`:

    months:
      "2027-02":
        costs:            # what -> EUR (neural networks and subscriptions included)
          elevenlabs: 22.0
        income: 12.5      # EUR, from postpilot's numbers
        minutes: 340      # production time

A project is one of his projects in `config/projects.toml`, an own channel, or `studio` for
costs the whole studio shares. Records are kept per project so the accounting project can
read each project alone and all of them together without a rewrite.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MONEY = Path("records") / "money"
SHARED = "studio"
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


class RecordsError(Exception):
    """A record is wrong or names an unknown project."""


@dataclass
class Month:
    costs: dict[str, float] = field(default_factory=dict)
    income: float | None = None  # None: not recorded yet (not the same as 0)
    minutes: int = 0

    @property
    def cost(self) -> float:
        return round(sum(self.costs.values()), 2)

    @property
    def net(self) -> float:
        return round((self.income or 0.0) - self.cost, 2)


def _path(data: Path, project: str) -> Path:
    return data / MONEY / f"{project}.yaml"


def _eur(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
        raise RecordsError(f"{where}: EUR must be a number, 0 or more")
    return round(float(value), 2)


def load(data: Path, project: str) -> dict[str, Month]:
    """The project's months, oldest first; none when it has no file yet."""
    path = _path(data, project)
    if not path.exists():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raw = doc.get("months") if isinstance(doc, dict) else None
    if not isinstance(raw, dict):
        raise RecordsError(f"{path}: needs a map 'months'")
    months = {}
    for key, item in raw.items():
        where = f"{path}: {key}"
        if not isinstance(key, str) or not _MONTH.match(key) or not isinstance(item, dict):
            raise RecordsError(f'{where}: months are "YYYY-MM" with costs, income, minutes')
        costs = item.get("costs") or {}
        if not isinstance(costs, dict):
            raise RecordsError(f"{where}: 'costs' maps what to EUR")
        minutes = item.get("minutes", 0)
        if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes < 0:
            raise RecordsError(f"{where}: 'minutes' must be a whole number, 0 or more")
        months[key] = Month(
            costs={str(k): _eur(v, f"{where} cost {k}") for k, v in costs.items()},
            income=None if item.get("income") is None else _eur(item["income"], f"{where} income"),
            minutes=minutes,
        )
    return dict(sorted(months.items()))


def _save(data: Path, project: str, months: dict[str, Month]) -> None:
    body = {
        "months": {
            key: {"costs": dict(sorted(m.costs.items())), "income": m.income, "minutes": m.minutes}
            for key, m in sorted(months.items())
        }
    }
    path = _path(data, project)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(body, allow_unicode=True, sort_keys=False), encoding="utf-8")


def projects(data: Path, known: tuple[str, ...]) -> list[str]:
    """Projects with records, and every known one, sorted."""
    folder = data / MONEY
    found = {p.stem for p in folder.glob("*.yaml")} if folder.is_dir() else set()
    return sorted(found | set(known))


def record(
    data: Path,
    project: str,
    month: str,
    known: tuple[str, ...],
    costs: dict[str, float] | None = None,
    income: float | None = None,
    minutes: int | None = None,
) -> Month:
    """Set what is given for one month of one project (a cost by its name); returns the month."""
    if project not in known and project != SHARED:
        raise RecordsError(f"unknown project {project!r}; known: {', '.join(known)}, {SHARED}")
    if not _MONTH.match(month):
        raise RecordsError(f"month must be YYYY-MM, not {month!r}")
    if costs is None and income is None and minutes is None:
        raise RecordsError("nothing to record: give a cost, the income or the minutes")
    months = load(data, project)
    entry = months.setdefault(month, Month())
    for name, eur in (costs or {}).items():
        if not _NAME.match(name):
            raise RecordsError(f"cost name must be short latin words with '-', not {name!r}")
        entry.costs[name] = _eur(eur, f"cost {name}")
    if income is not None:
        entry.income = _eur(income, "income")
    if minutes is not None:
        if minutes < 0:
            raise RecordsError("minutes cannot be below 0")
        entry.minutes = minutes
    _save(data, project, months)
    return entry


@dataclass(frozen=True)
class Total:
    cost: float
    income: float
    minutes: int

    @property
    def net(self) -> float:
        return round(self.income - self.cost, 2)


def total(months: list[Month]) -> Total:
    return Total(
        round(sum(m.cost for m in months), 2),
        round(sum(m.income or 0.0 for m in months), 2),
        sum(m.minutes for m in months),
    )


def overview(
    data: Path, names: list[str], month: str | None = None
) -> tuple[dict[str, Total], Total]:
    """Per project and for all of them together; one month or all months."""
    per: dict[str, Total] = {}
    for name in names:
        months = [m for key, m in load(data, name).items() if month is None or key == month]
        per[name] = total(months)
    every = Total(
        round(sum(t.cost for t in per.values()), 2),
        round(sum(t.income for t in per.values()), 2),
        sum(t.minutes for t in per.values()),
    )
    return per, every


def income(data: Path, project: str) -> dict[str, float]:
    """Recorded income per month (months without it left out), for the monetization gate."""
    return {key: m.income for key, m in load(data, project).items() if m.income is not None}
