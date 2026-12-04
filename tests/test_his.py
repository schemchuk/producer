"""Apply and undo a growth change in his projects (T24, ADR 013, AC6, AC7, AC14)."""

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

from producer import bot, config, grow, his, levers, plan
from test_bot import FakeChat

NOW = datetime(2027, 3, 1, 10, 0, tzinfo=UTC)
GROWTH = """\
# Growth levers (a comment that must stay).

# The daily release.
release:
  time: "18:00"

length:
  min_s: 10
  max_s: 30

virality:
  weights: {V1: 25, V2: 15, V3: 20, V4: 10, V5: 10, V6: 10, V7: 10}
  bar: 70

briefs:
  topics: ""
  hook: ""
"""
CHECK = """\
import sys, yaml
doc = yaml.safe_load(open("growth.yaml"))
sys.exit(0 if "09:00" <= doc["release"]["time"] <= "22:00" else 1)
"""
NUMBERS = {"avp_median": 54.2, "start_hold_median": 0.71, "likes_per_100": None}


def git(where: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(where), *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


class FakeHub:
    """GitHub stand-in: a PR is the pushed branch; merge fast-forwards origin's main."""

    def __init__(self, origin: Path, live: Path, red: str | None = None) -> None:
        self.origin, self.live, self.red = origin, live, red
        self.prs: list[dict[str, str]] = []
        self.closed: list[str] = []
        self.live_seen: list[tuple[str, str]] = []

    def open_pr(self, repo: str, branch: str, title: str, body: str) -> str:
        # the live checkout is untouched while the change is made
        self.live_seen.append((git(self.live, "rev-parse", "HEAD"), git(self.live, "status", "-s")))
        self.prs.append({"repo": repo, "branch": branch, "title": title, "body": body})
        return f"https://github.com/{repo}/pull/{len(self.prs)}"

    def wait_green(self, repo: str, pr: str) -> str | None:
        return self.red

    def merge(self, repo: str, pr: str) -> None:
        branch = self.prs[int(pr.rsplit("/", 1)[1]) - 1]["branch"]
        git(self.origin, "update-ref", "refs/heads/main", f"refs/heads/{branch}")
        git(self.origin, "update-ref", "-d", f"refs/heads/{branch}")

    def close(self, repo: str, pr: str, why: str) -> None:
        self.closed.append(pr)
        branch = self.prs[int(pr.rsplit("/", 1)[1]) - 1]["branch"]
        git(self.origin, "update-ref", "-d", f"refs/heads/{branch}")


def _repos(tmp_path: Path) -> tuple[Path, Path]:
    seed, origin, live = tmp_path / "seed", tmp_path / "origin.git", tmp_path / "live"
    seed.mkdir()
    (seed / "growth.yaml").write_text(GROWTH, encoding="utf-8")
    (seed / "check.py").write_text(CHECK, encoding="utf-8")
    git(seed, "init", "-q", "-b", "main")
    git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed")
    subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(live)], check=True)
    for repo in (live,):
        git(repo, "config", "user.name", "producer")
        git(repo, "config", "user.email", "producer@example.invalid")
    # the live service commits content on main without pushing (as Hivewood does)
    (live / "episode.txt").write_text("content\n", encoding="utf-8")
    git(live, "add", ".")
    git(live, "commit", "-q", "-m", "content: episode")
    return origin, live


def _cfg(tmp_path: Path, live: Path, checks: tuple[str, ...] | None = None) -> config.Config:
    project = config.Project(
        name="hivewood", kind="his", stats=None, checkout=live,
        checks=checks if checks is not None else (f"{sys.executable} check.py",),
    )  # fmt: skip
    return config.Config(data=tmp_path / "data", projects=(project,))


def _plan(cfg: config.Config, lever: str, change: dict[str, Any], date: str = "2027-03-01") -> str:
    item = {
        "id": f"{date}-hivewood", "project": "hivewood", "status": "change", "videos": 10,
        "numbers": NUMBERS, "lever": lever, "rule": "test-rule", "change": change,
        "reason": "Середній перегляд нижче за правило.", "until": None, "skipped": [],
    }  # fmt: skip
    folder = cfg.data / plan.FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{date}.json").write_text(json.dumps({"date": date, "items": [item]}), "utf-8")
    return str(item["id"])


def _origin_growth(origin: Path) -> str:
    return git(origin, "show", "main:growth.yaml") + "\n"


def test_a_change_is_one_merged_pr_reported_and_undone_by_one_command(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live), FakeChat(), FakeHub(origin, live)
    before = (git(live, "rev-parse", "HEAD"), git(live, "status", "-s"))
    plan_id = _plan(cfg, "release-time", {"to": "19:00"})

    action = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")

    assert hub.live_seen == [before]  # live checkout untouched until the merge
    assert action.status == grow.DONE and action.plan == plan_id
    assert (action.old, action.new) == ('"18:00"', '"19:00"')
    assert action.pr == "https://github.com/schemchuk/hivewood/pull/1"
    pr = hub.prs[0]
    assert pr["branch"].startswith(f"feat/growth-{action.id}-release-time")
    assert "avp_median | 54.2" in pr["body"] and "likes_per_100" not in pr["body"]
    assert f"producer undo {action.id}" in pr["body"]
    merged = _origin_growth(origin)
    assert merged == GROWTH.replace('time: "18:00"', 'time: "19:00"')  # comments kept
    assert git(origin, "rev-list", "--count", "main") == "2"  # one commit
    assert "Producer-Action: " + action.id in git(origin, "log", "-1", "--format=%B", "main")
    # the live checkout pulled main and kept its own content commit
    assert 'time: "19:00"' in (live / "growth.yaml").read_text(encoding="utf-8")
    assert (live / "episode.txt").exists() and git(live, "status", "-s") == ""
    assert git(origin, "branch", "--list", "feat/*") == ""
    assert git(live, "worktree", "list").count("\n") == 0
    report = chat.sent[-1][0]
    assert "Зробив сам" in report and "18:00" in report and "19:00" in report
    assert "avp_median 54.2" in report and f"producer undo {action.id}" in report
    with pytest.raises(his.ApplyError, match="already applied"):
        his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")

    back = his.undo(cfg, levers.load(), action.id, chat, hub, NOW + timedelta(days=1),
                    tmp_path / "work")  # fmt: skip
    assert back.status == grow.UNDONE and back.revert_pr and back.revert_pr.endswith("/2")
    assert _origin_growth(origin) == GROWTH
    assert 'time: "18:00"' in (live / "growth.yaml").read_text(encoding="utf-8")
    assert "Відкотив" in chat.sent[-1][0]
    with pytest.raises(his.ApplyError, match="only a done change"):
        his.undo(cfg, levers.load(), action.id, chat, hub, NOW, tmp_path / "work")


def test_a_failing_project_check_stops_it_and_logs_why(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live, ("false",)), FakeChat(), FakeHub(origin, live)
    head = git(live, "rev-parse", "HEAD")
    plan_id = _plan(cfg, "release-time", {"to": "19:00"})
    with pytest.raises(his.ApplyError, match="checks failed"):
        his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert hub.prs == [] and _origin_growth(origin) == GROWTH
    assert git(live, "rev-parse", "HEAD") == head and git(live, "status", "-s") == ""
    assert git(live, "branch", "--list", "feat/*") == ""
    [logged] = grow.Log(cfg.data).all()
    assert logged.status == grow.REFUSED and "false failed" in logged.why
    assert "Не застосував" in chat.sent[-1][0]
    assert his.pending(cfg) == []  # a refused item is not tried again by the timer


def test_red_ci_closes_the_pr_and_merges_nothing(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat = _cfg(tmp_path, live), FakeChat()
    hub = FakeHub(origin, live, red="test (ubuntu) fail")
    plan_id = _plan(cfg, "release-time", {"to": "19:00"})
    with pytest.raises(his.ApplyError, match="not green"):
        his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert hub.closed == ["https://github.com/schemchuk/hivewood/pull/1"]
    assert _origin_growth(origin) == GROWTH


def test_a_words_lever_gets_only_the_brief_from_the_rules(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live), FakeChat(), FakeHub(origin, live)
    plan_id = _plan(cfg, "hook", {"brief": "hook-sooner"})
    his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    doc = yaml.safe_load(_origin_growth(origin))
    assert doc["briefs"]["hook"] == plan.load_rules().briefs["hook-sooner"]
    assert doc["briefs"]["topics"] == ""

    other = _plan(cfg, "hook", {"to": "Перший рядок, написаний продюсером"}, "2027-03-08")
    with pytest.raises(plan.PlanError, match="never by text"):
        his.apply(cfg, levers.load(), other, chat, hub, NOW, tmp_path / "work")


def test_a_lever_his_project_guards_waits_for_his_yes(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live), FakeChat(), FakeHub(origin, live)
    plan_id = _plan(cfg, "virality-bar", {"to": 75})
    waiting = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert waiting.status == grow.WAITS and hub.prs == []
    assert chat.sent[-1][1] is not None and "Без твого «так»" in chat.sent[-1][0]
    with pytest.raises(his.ApplyError, match="waits for his"):
        his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")

    with bot.Store(cfg.data).edit() as answers:
        answers[waiting.id].status = bot.YES
    done = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert done.id == waiting.id and done.status == grow.DONE
    assert yaml.safe_load(_origin_growth(origin))["virality"]["bar"] == 75


def test_no_answer_refuses_the_waiting_change(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live), FakeChat(), FakeHub(origin, live)
    plan_id = _plan(cfg, "virality-bar", {"to": 75})
    waiting = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    with bot.Store(cfg.data).edit() as answers:
        answers[waiting.id].status = bot.NO
    refused = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert refused.status == grow.REFUSED and hub.prs == []
    assert [a.status for a in grow.Log(cfg.data).all()] == [grow.REFUSED]


def test_a_dirty_live_checkout_is_not_pulled(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live), FakeChat(), FakeHub(origin, live)
    (live / "episode.txt").write_text("being written\n", encoding="utf-8")
    plan_id = _plan(cfg, "length", {"to": {"min": 10, "max": 25}})
    action = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert action.new == '{"min": 10, "max": 25}'
    assert yaml.safe_load(_origin_growth(origin))["length"] == {"min_s": 10, "max_s": 25}
    assert "max_s: 30" in (live / "growth.yaml").read_text(encoding="utf-8")
    assert "Живий checkout ще без зміни" in chat.sent[-1][0]


def test_edit_keeps_comments_and_refuses_a_key_inside_a_flow_mapping() -> None:
    out = his.edit(GROWTH, {"length.max_s": 25, "virality.bar": 75})
    assert out.count("#") == GROWTH.count("#")
    assert yaml.safe_load(out)["length"]["max_s"] == 25
    with pytest.raises(his.ApplyError, match="line of its own"):
        his.edit(GROWTH, {"virality.weights.V1": 30})
    with pytest.raises(his.ApplyError, match="not in the file"):
        his.edit(GROWTH, {"release.weekdays": [1]})


def test_the_plan_steps_from_the_value_in_the_checkout(tmp_path: Path) -> None:
    root = tmp_path / "hw"
    root.mkdir()
    (root / "growth.yaml").write_text(
        GROWTH.replace("max_s: 30", "max_s: 25").replace('"18:00"', '"20:00"'), "utf-8"
    )
    project = levers.live(levers.load().project("hivewood"), root)
    assert project.lever("length").now == {"min": 10, "max": 25}
    assert project.lever("release-time").now == "20:00"
    assert project.lever("hook").now is None  # words are never read as a value


def test_config_reads_checkout_and_checks() -> None:
    cfg = config.parse(
        '[data]\npath = "/tmp/producer-data-test"\n[[project]]\nname = "hivewood"\n'
        'kind = "his"\ncheckout = "~/hw"\nchecks = ["uv run pytest -q"]\n'
    )
    project = cfg.project("hivewood")
    assert project.checkout == Path("~/hw").expanduser()
    assert project.checks == ("uv run pytest -q",)
    with pytest.raises(config.ConfigError, match="checks"):
        config.parse(
            '[data]\npath = "/tmp/x"\n[[project]]\nname = "a"\nkind = "his"\nchecks = "pytest"\n'
        )


def test_channel_undo_leaves_his_changes_alone(tmp_path: Path) -> None:
    data = tmp_path / "data"
    with grow.Log(data).edit() as log:
        log.append(grow.Action("his-0001", "hivewood", "release-time", '"18:00"', '"19:00"',
                               "why", 0.0, False, grow.DONE, "2027-03-01T10:00:00Z"))  # fmt: skip
    with pytest.raises(grow.GrowError, match="no action to undo"):
        grow.undo(data, FakeChat(), NOW)
    with pytest.raises(grow.GrowError, match="not a channel action"):
        grow.undo(data, FakeChat(), NOW, "his-0001")


def test_a_question_not_sent_is_asked_again_never_skipped(tmp_path: Path) -> None:
    origin, live = _repos(tmp_path)
    cfg, chat, hub = _cfg(tmp_path, live), FakeChat(), FakeHub(origin, live)
    plan_id = _plan(cfg, "virality-bar", {"to": 75})
    with grow.Log(cfg.data).edit() as log:  # a run that logged the change but never asked
        at = "2027-03-01T10:00:00Z"
        log.append(
            grow.Action("his-0001", "hivewood", "virality-bar", None, "75", "why", 0.0, False,
                        grow.WAITS, at, plan=plan_id)
        )  # fmt: skip
    again = his.apply(cfg, levers.load(), plan_id, chat, hub, NOW, tmp_path / "work")
    assert again.status == grow.WAITS and hub.prs == []
    assert "his-0001" in bot.Store(cfg.data).all()
