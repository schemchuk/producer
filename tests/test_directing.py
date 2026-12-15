"""T36: the weekly block "Режисер", read from a fake director clone."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from producer import directing

NOW = datetime(2026, 12, 21, 9, 30, tzinfo=UTC)


def _git(path: Path, *args: str, when: str = "2026-12-20T10:00:00+00:00") -> None:
    env = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True, env=env)


def _clone(tmp_path: Path) -> Path:
    clone = tmp_path / "director"
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    _git(clone, "config", "user.email", "t@example.com")
    _git(clone, "config", "user.name", "test")
    _git(clone, "commit", "-q", "--allow-empty", "-m", "init", when="2026-12-01T10:00:00+00:00")
    return clone


def _lesson(clone: Path, lesson_id: str, title: str, when: str, rollback: bool = False) -> None:
    key = "Lesson-Rollback" if rollback else "Lesson-Id"
    subject = f"revert(lesson): {title}" if rollback else f"feat(lesson): {title}"
    _git(clone, "commit", "-q", "--allow-empty", "-m", f"{subject}\n\nWhy.\n\n{key}: {lesson_id}",
         when=when)  # fmt: skip


def test_a_week_with_lessons_drops_rates_and_a_wanted_check(tmp_path: Path) -> None:
    clone = _clone(tmp_path)
    _lesson(clone, "old-one", "Craft note: last month", "2026-12-10T10:00:00+00:00")
    _lesson(clone, "split-edits", "Craft note: split edits", "2026-12-16T10:00:00+00:00")
    _lesson(clone, "split-edits", "Craft note: split edits", "2026-12-18T10:00:00+00:00", True)
    _lesson(clone, "game", "Craft note: heightening the game", "2026-12-19T10:00:00+00:00")
    state = clone / ".git" / "director"
    state.mkdir()
    (state / "dropped.jsonl").write_text(
        json.dumps({"id": "too-old", "title": "x", "at": "2026-12-01T10:00:00+00:00"})
        + "\n"
        + json.dumps({"id": "loop", "title": "Loop rule", "at": "2026-12-17T08:00:00+00:00"})
        + "\n",
        encoding="utf-8",
    )
    work = {"days": {"2026-12-20": {"lively-comedy": {"yesterday": [1, 2], "week": [4, 9]}},
                     "2026-12-22": {"lively-comedy": {"week": [9, 9]}}}}  # fmt: skip
    (state / "work.json").write_text(json.dumps(work), encoding="utf-8")
    (clone / "knowledge").mkdir()
    (clone / "knowledge" / "wanted-checks.yaml").write_text(
        "- id: product-early\n  checks: the product early\n  first_asked: 2026-12-05\n"
        "  times: 1\n- id: payoff-near-end\n  checks: the payoff among the last shots\n"
        "  first_asked: 2026-12-15\n  times: 2\n",
        encoding="utf-8",
    )

    lines = directing.block(clone, NOW)

    assert lines[0] == "Режисер за тиждень: уроків збережено 2, відкинуто 1, відкочено 1."
    assert "  – Craft note: heightening the game" in lines
    assert "  – Craft note: split edits" in lines
    assert "Відкочено: split-edits." in lines
    assert "План з першої відповіді, за 7 днів: lively-comedy 4 з 9." in lines
    assert "Нові запити на перевірку: 1, задачі режисеру пишу сам." in lines
    assert "  – payoff-near-end: the payoff among the last shots" in lines
    assert not any("product-early" in line or "last month" in line for line in lines)


def test_a_week_with_no_kept_lesson_says_so(tmp_path: Path) -> None:
    clone = _clone(tmp_path)
    lines = directing.block(clone, NOW)
    assert lines == [
        "Режисер за тиждень: уроків збережено 0, відкинуто 0, відкочено 0.",
        "Збережених уроків за тиждень нема.",
        "План з першої відповіді: режисер ще не записав жодного.",
    ]


def test_no_clone_configured_no_block_and_a_missing_one_is_named(tmp_path: Path) -> None:
    assert directing.block(None, NOW) == []
    assert directing.block(tmp_path / "none", NOW) == [
        f"Режисер: клон {tmp_path / 'none'} не знайшов, блок пропущено."
    ]
    (tmp_path / "plain").mkdir()
    assert directing.block(tmp_path / "plain", NOW)[0].startswith("Режисер: не прочитав")
