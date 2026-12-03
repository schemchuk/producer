from pathlib import Path

import pytest

from curves import bump, curve, early, slide, step_at, weak
from producer import quality
from producer.quality import Curve, Rules, detect, load_rules

RULES = load_rules()


def _hits(rule_id: str, c: Curve, project: list[Curve] | None = None) -> list[quality.Hit]:
    rule = next(r for r in RULES.detectors if r.id == rule_id)
    return quality.DETECTORS[rule.detector](rule, c, project or [c], RULES)


def test_the_real_rules_load() -> None:
    assert RULES.min_videos == 5
    assert {r.id for r in RULES.detectors} == {
        "early-drop",
        "boundary-drop",
        "rewatch",
        "weak-finish",
    }


@pytest.mark.parametrize("rule_id", ["early-drop", "boundary-drop", "rewatch"])
def test_a_slow_slide_hits_nothing(rule_id: str) -> None:
    assert _hits(rule_id, curve(slide)) == []


def test_early_drop_hits_a_loss_in_the_first_second() -> None:
    [hit] = _hits("early-drop", curve(early))
    assert hit.target() == {"line_id": "l0"}
    assert (hit.start_s, hit.end_s) == (0.0, 3.0)
    assert hit.baseline == 1.0 and hit.value == pytest.approx(0.54)
    assert hit.confidence == "medium"  # fall 0.46 against 0.25


def test_early_drop_misses_a_cliff_later_on() -> None:
    assert _hits("early-drop", curve(step_at(5.0))) == []


def test_boundary_drop_hits_a_cliff_where_a_line_starts() -> None:
    [hit] = _hits("boundary-drop", curve(step_at(5.0)))
    assert hit.target() == {"line_id": "l2"}
    assert (hit.start_s, hit.end_s) == (4.5, 5.5)
    assert hit.baseline_kind == "before"
    assert hit.confidence == "high"


def test_boundary_drop_misses_a_cliff_inside_a_line() -> None:
    assert _hits("boundary-drop", curve(step_at(6.2))) == []


def test_boundary_drop_misses_a_small_step_at_a_boundary() -> None:
    assert _hits("boundary-drop", curve(step_at(5.0, size=0.03))) == []


def test_rewatch_hits_a_climb_and_points_at_its_peak() -> None:
    [hit] = _hits("rewatch", curve(bump))
    assert (hit.start_s, hit.end_s) == (6.0, 7.0)
    assert hit.target() == {"line_id": "l2"}
    assert hit.value > hit.baseline


def test_rewatch_misses_noise_under_the_threshold() -> None:
    wobble = curve(lambda t: slide(t) + (0.01 if 4.0 <= t < 4.2 else 0.0))
    assert _hits("rewatch", wobble) == []


def test_weak_finish_is_judged_against_the_projects_median() -> None:
    project = [curve(slide, f"v{i}") for i in range(4)] + [curve(weak, "v4")]
    [hit] = _hits("weak-finish", project[-1], project)
    assert hit.baseline_kind == "project_median"
    assert hit.videos == 5
    assert hit.target() == {"line_id": "l3"}
    assert [h for c in project[:4] for h in _hits("weak-finish", c, project)] == []


def test_below_five_videos_a_project_gets_only_not_enough_data() -> None:
    four = [curve(early, f"v{i}") for i in range(4)]
    result = detect(four, RULES)
    assert result.hits == []
    assert result.not_enough == {"p": 4}


def test_five_videos_are_enough() -> None:
    five = [curve(slide, f"v{i}") for i in range(4)] + [curve(step_at(5.0), "v4")]
    result = detect(five, RULES)
    assert result.not_enough == {}
    assert [(h.rule, h.curve.video_id) for h in result.hits] == [("boundary-drop", "v4")]


def test_projects_are_judged_apart() -> None:
    mine = [curve(slide, f"a{i}", "a") for i in range(4)] + [curve(weak, "a4", "a")]
    theirs = [curve(weak, f"b{i}", "b") for i in range(3)]
    result = detect(mine + theirs, RULES)
    assert result.not_enough == {"b": 3}
    assert {h.curve.project for h in result.hits} == {"a"}


def test_a_target_names_every_kind_the_timeline_has() -> None:
    c = curve(slide)
    beats = (quality.Segment("beat", "b1", 0.0, 6.0), quality.Segment("beat", "b2", 6.0, 10.0))
    shots = (quality.Segment("shot", "s1", 0.0, 4.0), quality.Segment("shot", "s2", 4.5, 10.0))
    c = Curve(**{**c.__dict__, "timeline": beats + shots})
    assert c.target(5.0) == {"beat_id": "b1", "shot_id": "s2"}
    assert c.target(4.2) == {"beat_id": "b1", "shot_id": "s2"}  # a gap: the next shot


def _rules(tmp_path: Path, detector: str) -> Path:
    (tmp_path / "settings.yaml").write_text(
        "min_videos: 5\nconfidence: {high: 2.0, medium: 1.4}\n", encoding="utf-8"
    )
    (tmp_path / "x.yaml").write_text(detector, encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("id: x\ndetector: guess\ndescription: d\n", "unknown detector"),
        ("id: y\ndetector: rewatch\ndescription: d\nmin_rise: 0.05\n", "id must be"),
        ("id: x\ndetector: rewatch\ndescription: d\n", "min_rise must be"),
        ("id: x\ndetector: rewatch\ndescription: d\nmin_rise: -1\n", "min_rise must be"),
        ("id: x\ndetector: rewatch\ndescription: d\nmin_rise: 0.1\nextra: 1\n", "unknown field"),
    ],
)
def test_a_bad_detector_file_fails_clearly(tmp_path: Path, text: str, error: str) -> None:
    with pytest.raises(quality.RulesError, match=error):
        load_rules(_rules(tmp_path, text))


def test_confidence_follows_the_strength() -> None:
    rules = Rules(min_videos=5, high=2.0, medium=1.4, detectors=())
    assert [rules.confidence(s) for s in (1.0, 1.4, 1.99, 2.0)] == [
        "low",
        "medium",
        "medium",
        "high",
    ]
