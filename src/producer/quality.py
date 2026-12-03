"""Quality findings on the training ground (T06, spec F9, ADR 009).

Deterministic detectors read the retention curves in the numbers cache and say where the
audience left, came back or did not stay to the end. Their thresholds live in
`knowledge/quality/*.yaml`. Each hit points at the beat, shot or line of the video's
timeline by id. A project with fewer curves than `min_videos` gets no hit at all, only
"not enough data". The model never decides a hit: `producer.hypotheses` only writes why.
"""

from __future__ import annotations

import bisect
import sqlite3
import statistics
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from producer.config import REPO_ROOT

KNOWLEDGE = REPO_ROOT / "knowledge" / "quality"
SETTINGS = "settings.yaml"
METRIC = "audienceWatchRatio"


class RulesError(Exception):
    """A detector file is wrong: unknown detector, missing or bad threshold."""


@dataclass(frozen=True)
class Segment:
    kind: str
    id: str
    start_s: float
    end_s: float


@dataclass(frozen=True)
class Curve:
    """One video's retention curve and timeline, as the numbers cache holds them."""

    project: str
    video_id: str
    episode_id: str
    plan_id: str | None
    duration_s: float
    ratios: tuple[float, ...]  # elapsedVideoTimeRatio, rising
    watch: tuple[float, ...]  # audienceWatchRatio at each ratio
    timeline: tuple[Segment, ...]

    def at(self, seconds: float) -> float:
        """The share watching at `seconds`, read off the curve between its points."""
        x = min(max(seconds / self.duration_s, self.ratios[0]), self.ratios[-1])
        i = bisect.bisect_left(self.ratios, x)
        if self.ratios[i] == x or i == 0:
            return self.watch[i]
        x0, x1 = self.ratios[i - 1], self.ratios[i]
        y0, y1 = self.watch[i - 1], self.watch[i]
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

    def seconds(self, i: int) -> float:
        return self.ratios[i] * self.duration_s

    def target(self, anchor_s: float) -> dict[str, str]:
        """The beat, shot and line at `anchor_s`, one per kind the timeline has.

        In a gap between two segments of a kind the next one is taken (what the viewer was
        waiting for), after the last one the last.
        """
        target: dict[str, str] = {}
        for kind in ("beat", "shot", "line"):
            segments = [s for s in self.timeline if s.kind == kind]
            if not segments:
                continue
            hit = next((s for s in segments if s.start_s <= anchor_s < s.end_s), None)
            if hit is None:
                hit = next((s for s in segments if s.start_s > anchor_s), segments[-1])
            target[f"{kind}_id"] = hit.id
        return target


@dataclass(frozen=True)
class Hit:
    """A detector's verdict on one moment of one video."""

    rule: str
    curve: Curve
    start_s: float
    end_s: float
    anchor_s: float
    value: float
    baseline: float
    baseline_kind: str  # "before" or "project_median"
    videos: int
    strength: float
    confidence: str

    def target(self) -> dict[str, str]:
        return self.curve.target(self.anchor_s)


@dataclass(frozen=True)
class Rule:
    id: str
    detector: str
    description: str
    params: Mapping[str, float]


@dataclass(frozen=True)
class Rules:
    min_videos: int
    high: float
    medium: float
    detectors: tuple[Rule, ...]

    def confidence(self, strength: float) -> str:
        if strength >= self.high:
            return "high"
        if strength >= self.medium:
            return "medium"
        return "low"


# What each detector needs from its file, besides id, detector and description.
_PARAMS: dict[str, tuple[str, ...]] = {
    "early_drop": ("window_s", "min_fall"),
    "boundary_drop": ("window_s", "min_fall", "factor"),
    "rewatch": ("min_rise",),
    "weak_finish": ("tail_share", "max_ratio"),
}


def _number(raw: Mapping[str, Any], key: str, where: str) -> float:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
        raise RulesError(f"{where}: {key} must be a number above 0, got {value!r}")
    return float(value)


def _yaml(path: Path) -> Mapping[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise RulesError(f"{path.name}: cannot read: {error}") from error
    if not isinstance(raw, dict):
        raise RulesError(f"{path.name}: must be a mapping")
    return raw


def load_rules(folder: Path = KNOWLEDGE) -> Rules:
    settings = _yaml(folder / SETTINGS)
    min_videos = settings.get("min_videos")
    if isinstance(min_videos, bool) or not isinstance(min_videos, int) or min_videos < 1:
        raise RulesError(f"{SETTINGS}: min_videos must be a whole number from 1")
    levels = settings.get("confidence")
    if not isinstance(levels, dict):
        raise RulesError(f"{SETTINGS}: confidence must hold high and medium")
    high = _number(levels, "high", SETTINGS)
    medium = _number(levels, "medium", SETTINGS)
    if not 1 <= medium <= high:
        raise RulesError(f"{SETTINGS}: confidence needs 1 <= medium <= high")

    detectors: list[Rule] = []
    for path in sorted(folder.glob("*.yaml")):
        if path.name == SETTINGS:
            continue
        raw = _yaml(path)
        rule_id, detector = raw.get("id"), raw.get("detector")
        if not isinstance(rule_id, str) or rule_id != path.stem:
            raise RulesError(f"{path.name}: id must be {path.stem!r}")
        if detector not in _PARAMS:
            raise RulesError(f"{path.name}: unknown detector {detector!r}")
        description = raw.get("description")
        if not isinstance(description, str) or not description.strip():
            raise RulesError(f"{path.name}: description is missing")
        params = {key: _number(raw, key, path.name) for key in _PARAMS[detector]}
        unknown = set(raw) - {"id", "detector", "description", *params}
        if unknown:
            raise RulesError(f"{path.name}: unknown field(s) {', '.join(sorted(unknown))}")
        detectors.append(Rule(rule_id, detector, " ".join(description.split()), params))
    if not detectors:
        raise RulesError(f"no detector in {folder}")
    return Rules(min_videos, high, medium, tuple(detectors))


# Detectors. Each takes its rule, the curve, every curve of the project and the rules, and
# returns its hits on that curve. Falls and rises are shares of the value before them.

Detector = Callable[[Rule, Curve, list[Curve], Rules], list[Hit]]


def _hit(
    rule: Rule,
    curve: Curve,
    rules: Rules,
    *,
    start_s: float,
    end_s: float,
    anchor_s: float,
    value: float,
    baseline: float,
    baseline_kind: str = "before",
    videos: int = 1,
    strength: float,
) -> Hit:
    return Hit(
        rule=rule.id,
        curve=curve,
        start_s=round(start_s, 3),
        end_s=round(end_s, 3),
        anchor_s=anchor_s,
        value=round(value, 4),
        baseline=round(baseline, 4),
        baseline_kind=baseline_kind,
        videos=videos,
        strength=strength,
        confidence=rules.confidence(strength),
    )


def _fall(before: float, after: float) -> float:
    return (before - after) / before if before > 0 else 0.0


def _steepest(curve: Curve, start_s: float, end_s: float) -> float:
    """Where the curve falls fastest between two moments (the middle of that step)."""
    best, anchor = float("-inf"), start_s
    for i in range(1, len(curve.ratios)):
        a, b = curve.seconds(i - 1), curve.seconds(i)
        if b <= start_s or a >= end_s:
            continue
        step = curve.watch[i - 1] - curve.watch[i]
        if step > best:
            best, anchor = step, (max(a, start_s) + min(b, end_s)) / 2
    return anchor


def early_drop(rule: Rule, curve: Curve, project: list[Curve], rules: Rules) -> list[Hit]:
    window = min(rule.params["window_s"], curve.duration_s)
    first = curve.seconds(0)
    before, after = curve.at(first), curve.at(window)
    fall = _fall(before, after)
    if fall < rule.params["min_fall"]:
        return []
    return [
        _hit(
            rule,
            curve,
            rules,
            start_s=first,
            end_s=window,
            anchor_s=_steepest(curve, first, window),
            value=after,
            baseline=before,
            strength=fall / rule.params["min_fall"],
        )
    ]


def boundary_drop(rule: Rule, curve: Curve, project: list[Curve], rules: Rules) -> list[Hit]:
    width = rule.params["window_s"]
    first, last = curve.seconds(0), curve.seconds(len(curve.ratios) - 1)
    # The video's usual fall over a window of the same width, at every point of the curve.
    falls = [
        _fall(curve.at(t - width), curve.at(t + width))
        for t in (curve.seconds(i) for i in range(len(curve.ratios)))
        if first <= t - width and t + width <= last
    ]
    usual = max(statistics.median(falls), 0.0) if falls else 0.0
    hits: list[Hit] = []
    boundaries = sorted({s.start_s for s in curve.timeline if s.start_s > first})
    for t in boundaries:
        if t - width < first or t + width > last:
            continue
        before, after = curve.at(t - width), curve.at(t + width)
        fall = _fall(before, after)
        if fall < rule.params["min_fall"] or fall < rule.params["factor"] * usual:
            continue
        hits.append(
            _hit(
                rule,
                curve,
                rules,
                start_s=t - width,
                end_s=t + width,
                anchor_s=t,
                value=after,
                baseline=before,
                strength=fall / rule.params["min_fall"],
            )
        )
    return hits


def rewatch(rule: Rule, curve: Curve, project: list[Curve], rules: Rules) -> list[Hit]:
    """Each run where the curve climbs: from its low to its peak."""
    hits: list[Hit] = []
    i, n = 1, len(curve.watch)
    while i < n:
        if curve.watch[i] <= curve.watch[i - 1]:
            i += 1
            continue
        low = i - 1
        while i < n and curve.watch[i] > curve.watch[i - 1]:
            i += 1
        peak = i - 1
        before, after = curve.watch[low], curve.watch[peak]
        rise = (after - before) / before if before > 0 else 0.0
        if rise >= rule.params["min_rise"]:
            hits.append(
                _hit(
                    rule,
                    curve,
                    rules,
                    start_s=curve.seconds(low),
                    end_s=curve.seconds(peak),
                    anchor_s=curve.seconds(peak),
                    value=after,
                    baseline=before,
                    strength=rise / rule.params["min_rise"],
                )
            )
    return hits


def _tail(curve: Curve, share: float) -> float:
    """The mean share watching over the last `share` of the video's length."""
    since = 1 - share
    values = [w for r, w in zip(curve.ratios, curve.watch, strict=True) if r >= since]
    return statistics.fmean(values) if values else curve.watch[-1]


def weak_finish(rule: Rule, curve: Curve, project: list[Curve], rules: Rules) -> list[Hit]:
    share = rule.params["tail_share"]
    median = statistics.median(_tail(c, share) for c in project)
    value = _tail(curve, share)
    if median <= 0 or value > rule.params["max_ratio"] * median:
        return []
    shortfall = 1 - value / median
    start = max(curve.duration_s * (1 - share), 0.0)
    return [
        _hit(
            rule,
            curve,
            rules,
            start_s=start,
            end_s=curve.duration_s,
            anchor_s=start,
            value=value,
            baseline=median,
            baseline_kind="project_median",
            videos=len(project),
            strength=shortfall / (1 - rule.params["max_ratio"]),
        )
    ]


DETECTORS: dict[str, Detector] = {
    "early_drop": early_drop,
    "boundary_drop": boundary_drop,
    "rewatch": rewatch,
    "weak_finish": weak_finish,
}


@dataclass
class Result:
    hits: list[Hit]
    not_enough: dict[str, int]  # project -> how many curves it has


def detect(curves: Iterable[Curve], rules: Rules) -> Result:
    """Run every detector on every curve of every project with enough curves."""
    projects: dict[str, list[Curve]] = {}
    for curve in curves:
        projects.setdefault(curve.project, []).append(curve)
    result = Result(hits=[], not_enough={})
    for name, items in sorted(projects.items()):
        if len(items) < rules.min_videos:
            result.not_enough[name] = len(items)
            continue
        for curve in items:
            if not curve.timeline:
                continue  # a hit must point at a beat, shot or line
            for rule in rules.detectors:
                for hit in DETECTORS[rule.detector](rule, curve, items, rules):
                    result.hits.append(hit)
    return result


def curves(conn: sqlite3.Connection, projects: Iterable[str] = ()) -> list[Curve]:
    """Videos with a retention curve in the numbers cache, with their timelines."""
    wanted = list(projects)
    rows = conn.execute(
        "SELECT project, video_id, episode_id, plan_id, duration_s FROM videos"
        " WHERE retention_status = 'ok' ORDER BY project, published_at, video_id"
    ).fetchall()
    found: list[Curve] = []
    for project, video_id, episode_id, plan_id, duration_s in rows:
        if wanted and project not in wanted:
            continue
        points = conn.execute(
            "SELECT elapsed_ratio, audience_watch_ratio FROM retention"
            " WHERE video_id = ? ORDER BY elapsed_ratio",
            (video_id,),
        ).fetchall()
        if len(points) < 2:
            continue
        segments = conn.execute(
            "SELECT kind, segment_id, start_s, end_s FROM timeline"
            " WHERE video_id = ? ORDER BY start_s, position",
            (video_id,),
        ).fetchall()
        found.append(
            Curve(
                project=project,
                video_id=video_id,
                episode_id=episode_id,
                plan_id=plan_id,
                duration_s=duration_s,
                ratios=tuple(p[0] for p in points),
                watch=tuple(p[1] for p in points),
                timeline=tuple(Segment(*s) for s in segments),
            )
        )
    return found


def counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Every project in the cache with how many curves it has (zero included)."""
    rows = conn.execute(
        "SELECT project, SUM(retention_status = 'ok') FROM videos GROUP BY project"
    ).fetchall()
    return {project: int(n or 0) for project, n in rows}
