"""Retention curves for the quality tests: a 10-second video, a point every 0.1 s, four
lines of 2.5 s each (l0..l3). Each curve is a slow slide plus one shape on top."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from producer.quality import Curve, Segment

DURATION = 10.0
RATIOS = tuple(round(i / 100, 2) for i in range(101))
TIMELINE = tuple(Segment("line", f"l{i}", i * 2.5, (i + 1) * 2.5) for i in range(4))
SAMPLE = Path(__file__).parent / "samples" / "stats.v1.json"

Shape = Callable[[float], float]


def slide(t: float) -> float:
    """The usual slow loss: 1.0 at the start, 0.8 at the end."""
    return 1.0 - 0.02 * t


def early(t: float) -> float:
    """Loses 40% in the first second, then slides."""
    return slide(t) - 0.4 * min(t, 1.0)


def step_at(at: float, size: float = 0.15) -> Shape:
    """A cliff of `size` within 0.1 s after `at`."""
    return lambda t: slide(t) - (size if t >= at + 0.1 else 0.0)


def bump(t: float) -> float:
    """Climbs by 0.1 from 6.0 s to 7.0 s (viewers going back), then holds the gain."""
    return slide(t) + 0.1 * min(max(t - 6.0, 0.0), 1.0)


def weak(t: float) -> float:
    """Slides to half by the end."""
    return 1.0 - 0.05 * t


def curve(shape: Shape, video_id: str = "vid", project: str = "p") -> Curve:
    return Curve(
        project=project,
        video_id=video_id,
        episode_id="ep001",
        plan_id=None,
        duration_s=DURATION,
        ratios=RATIOS,
        watch=tuple(round(shape(r * DURATION), 4) for r in RATIOS),
        timeline=TIMELINE,
    )


def stats_doc(shape: Shape, video_id: str, project: str = "sample-project") -> dict[str, Any]:
    """A `stats/v1` file holding the curve, for the tests that go through the cache."""
    doc: dict[str, Any] = copy.deepcopy(json.loads(SAMPLE.read_text(encoding="utf-8")))
    c = curve(shape, video_id, project)
    doc["project"] = project
    doc["video_id"] = video_id
    doc["duration_s"] = DURATION
    doc["retention"] = {
        "status": "ok",
        "points": [
            {
                "elapsedVideoTimeRatio": r,
                "audienceWatchRatio": w,
                "relativeRetentionPerformance": 0.5,
            }
            for r, w in zip(c.ratios, c.watch, strict=True)
        ],
    }
    doc["timeline"] = [
        {"kind": s.kind, "id": s.id, "start_s": s.start_s, "end_s": s.end_s} for s in TIMELINE
    ]
    return doc


# Five videos of one project: two plain, a rewatch, an early loss (also a weak finish) and a
# cliff at a line boundary. The recorded hypothesis answer is for exactly these.
FIVE_SHAPES: list[tuple[str, Shape]] = [
    ("vid0000000A", slide),
    ("vid0000000B", slide),
    ("vid0000000C", bump),
    ("vid0000000D", early),
    ("vid0000000E", step_at(5.0)),
]
