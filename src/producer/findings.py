"""Write the run's quality findings as `findings/<date>.json` in the data clone (T06).

The detectors (`producer.quality`) decide every hit; `claude -p` through the brain's runner
only writes each hit's hypothesis. The file is checked against `findings/v1` before it is
written; a run that cannot get a hypothesis for every hit writes nothing.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from brain.claude import Claude, ClaudeError, Job

from producer import contracts, numbers
from producer.config import REPO_ROOT, Config
from producer.quality import Hit, Rules, counts, curves, detect, load_rules

PROMPTS = REPO_ROOT / "prompts"
SKILL = REPO_ROOT / "skills" / "vendor" / "yt-retention" / "SKILL.md"
FOLDER = Path("findings")
JOB = Job("hypothesis", timeout=10 * 60)


class Asker(Protocol):
    def ask(self, job: Job, task: str) -> dict[str, Any]: ...


def claude() -> Claude:
    """The brain's runner with the producer's prompts, run from this repo."""
    return Claude(prompts=PROMPTS, cwd=REPO_ROOT)


@dataclass
class Run:
    findings: list[dict[str, Any]] = field(default_factory=list)
    not_enough: dict[str, int] = field(default_factory=dict)
    path: Path | None = None


def _ids(hits: list[Hit]) -> list[str]:
    """One id per hit: rule, video and the segment it points at; numbered when repeated."""
    seen: dict[str, int] = {}
    ids = []
    for hit in hits:
        segment = next(iter(hit.target().values()))
        base = f"{hit.rule}:{hit.curve.video_id}:{segment}"
        seen[base] = seen.get(base, 0) + 1
        ids.append(base if seen[base] == 1 else f"{base}:{seen[base]}")
    return ids


def _share(seconds: float, duration: float) -> float:
    return round(min(max(seconds / duration, 0.0), 1.0), 4)


def _finding(hit_id: str, hit: Hit, hypothesis: str) -> dict[str, Any]:
    curve = hit.curve
    source: dict[str, str] = {
        "project": curve.project,
        "video_id": curve.video_id,
        "episode_id": curve.episode_id,
    }
    if curve.plan_id:
        source["plan_id"] = curve.plan_id
    return {
        "id": hit_id,
        "kind": "quality",
        "source": source,
        "moment": {
            "start_s": hit.start_s,
            "end_s": hit.end_s,
            "start_share": _share(hit.start_s, curve.duration_s),
            "end_share": _share(hit.end_s, curve.duration_s),
        },
        "target": hit.target(),
        "numbers": {
            "metric": "audienceWatchRatio",
            "value": hit.value,
            "baseline": hit.baseline,
            "baseline_kind": hit.baseline_kind,
            "videos": hit.videos,
        },
        "hypothesis": hypothesis,
        "confidence": hit.confidence,
        "rule": hit.rule,
    }


def task(ids: list[str], hits: list[Hit], rules: Rules) -> str:
    """The model's input: ids and numbers only. No line text exists here to pass on."""
    described = {rule.id: rule.description for rule in rules.detectors}
    items = [
        {
            "id": hit_id,
            "rule": hit.rule,
            "rule_says": described[hit.rule],
            "project": hit.curve.project,
            "video_length_s": hit.curve.duration_s,
            "moment_s": [hit.start_s, hit.end_s],
            "target": hit.target(),
            "metric": "audienceWatchRatio",
            "value": hit.value,
            "baseline": hit.baseline,
            "baseline_kind": hit.baseline_kind,
            "videos": hit.videos,
            "confidence": hit.confidence,
        }
        for hit_id, hit in zip(ids, hits, strict=True)
    ]
    skill = SKILL.read_text(encoding="utf-8")
    return (
        f"## Hits\n\n```json\n{json.dumps(items, indent=2)}\n```\n\n"
        f"## Reading guide: yt-retention (MIT, vendored)\n\n{skill}"
    )


def hypotheses(asker: Asker, ids: list[str], hits: list[Hit], rules: Rules) -> dict[str, str]:
    answer = asker.ask(JOB, task(ids, hits, rules))
    texts: dict[str, str] = {}
    for item in answer["hypotheses"]:
        if item["id"] not in ids:
            raise ClaudeError(f"hypothesis: unknown hit id {item['id']!r}")
        if item["id"] in texts:
            raise ClaudeError(f"hypothesis: hit {item['id']!r} answered twice")
        texts[item["id"]] = " ".join(item["text"].split())
    missing = [i for i in ids if i not in texts]
    if missing:
        raise ClaudeError(f"hypothesis: no answer for {', '.join(missing)}")
    return texts


def run(
    cfg: Config,
    asker: Asker,
    projects: list[str] | None = None,
    now: datetime | None = None,
    rules: Rules | None = None,
) -> Run:
    """Detect, ask for hypotheses, check against `findings/v1`, write the day's file."""
    rules = rules or load_rules()
    now = now or datetime.now(UTC)
    conn = numbers.connect(cfg)
    try:
        found = curves(conn, projects or ())
        per_project = counts(conn)
    finally:
        conn.close()
    result = detect(found, rules)
    hits = result.hits
    ids = _ids(hits)
    texts = hypotheses(asker, ids, hits, rules) if hits else {}

    report = Run()
    report.not_enough = {
        name: n
        for name, n in sorted(per_project.items())
        if n < rules.min_videos and (not projects or name in projects)
    }
    report.findings = [_finding(i, hit, texts[i]) for i, hit in zip(ids, hits, strict=True)]
    doc = {
        "contract": "findings/v1",
        "made_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "findings": report.findings,
    }
    contracts.validate(doc, "findings")
    folder = cfg.data / FOLDER
    folder.mkdir(exist_ok=True)
    report.path = folder / f"{now:%Y-%m-%d}.json"
    report.path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
