"""The producer improves its own learning, every day (T34, his word 2026-12-14).

One run: a worktree of this repo from `origin/main`, `claude -p` with
`prompts/improve-learning.md` finds the weakest point of the learning and commits one task
with its code and tests. The producer then checks the commit itself: only `ALLOWED` files,
the full test suite green; pushes, opens a PR, waits for green CI and merges it. Anything
else is thrown away and said plainly. Each run is logged in `records/improve.json` of the
data clone, so the next run does not repeat it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from brain import free as free_llm

from producer import config
from producer.his import ApplyError, Hub
from producer.learn import TEST_COMMAND, Check

REPO = "schemchuk/producer"
PROMPT = config.REPO_ROOT / "prompts" / "improve-learning.md"
LOG = Path("records") / "improve.json"
TIMEOUT = 90 * 60
# What a run may change: the learning, its knowledge files, tests, the task list.
ALLOWED = (
    "src/producer/learn.py",
    "src/producer/learn_*.py",
    "src/producer/patterns.py",
    "src/producer/his_learn.py",
    "src/producer/quality.py",
    "src/producer/cli.py",
    "knowledge/market/formats.yaml",
    "knowledge/market/value.yaml",
    "src/producer/value.py",
    "knowledge/market/queries.yaml",
    "knowledge/quality/*.yaml",
    "tests/test_*.py",
    "tests/samples/*",
    "docs/03-tasks.md",
)
TOOLS = ("Read", "Edit", "Write", "Grep", "Glob", "Bash(uv run *)", "Bash(git *)")

Agent = Callable[[str, Path], str]  # (prompt, worktree) -> the agent's text answer


@dataclass(frozen=True)
class Outcome:
    status: str  # merged | nothing | refused | failed
    line: str  # one Ukrainian line for him
    task: str | None = None
    pr: str | None = None


FREE_URL = "http://127.0.0.1:3001/"  # the local FreeLLMAPI, Anthropic Messages API too (T38)
FREE_MODEL = "auto"
FALLBACK_HINTS = ("hit your", "usage limit", "weekly limit", "rate limit", "out of usage",
                  "not logged in", "please run /login", "invalid api key")  # fmt: skip

Runner = Callable[..., subprocess.CompletedProcess[str]]


def free_env(environ: Mapping[str, str] | None = None) -> dict[str, str] | None:
    """Claude Code's environment against the free router, or None when it is switched off
    or has no key (the brain's switch and key, T20)."""
    env = dict(os.environ if environ is None else environ)
    if free_llm.switched_off(env):
        return None
    key = free_llm.load_key(env)
    if not key:
        return None
    env.pop("ANTHROPIC_API_KEY", None)
    model = {"ANTHROPIC_MODEL": FREE_MODEL, "ANTHROPIC_SMALL_FAST_MODEL": FREE_MODEL,
             "CLAUDE_CODE_SUBAGENT_MODEL": FREE_MODEL}  # fmt: skip
    return env | model | {"ANTHROPIC_BASE_URL": FREE_URL, "ANTHROPIC_AUTH_TOKEN": key}


def claude(
    prompt: str,
    root: Path,
    runner: Runner = subprocess.run,
    environ: Mapping[str, str] | None = None,
) -> str:
    """The agent of a real run: Claude Code, headless, only the tools of `TOOLS`. When Claude
    has reached its limit or is logged out, the same Claude Code on the free router (T38)."""
    args = ["claude", "-p", "--output-format", "text", "--permission-mode", "dontAsk",
            "--strict-mcp-config", "--no-session-persistence",
            "--allowedTools", *TOOLS]  # fmt: skip

    def once(env: dict[str, str] | None) -> subprocess.CompletedProcess[str]:
        return runner(
            args, input=prompt, cwd=root, capture_output=True, text=True, timeout=TIMEOUT,
            check=False, env=env,
        )  # fmt: skip

    done = once(None if environ is None else dict(environ))
    if done.returncode == 0:
        return done.stdout
    said = (done.stderr or done.stdout).strip()
    free = free_env(environ) if any(h in said.lower() for h in FALLBACK_HINTS) else None
    if free is None:
        raise ApplyError(f"claude: {said[-300:]}")
    again = once(free)
    if again.returncode != 0:
        tail = (again.stderr or again.stdout).strip()[-200:]
        raise ApplyError(f"claude: {said[-150:]}; FreeLLMAPI: {tail}")
    return f"{again.stdout}\n{FREE_MARK}"


FREE_MARK = "(via FreeLLMAPI: Claude at its limit)"


def clone_tests(root: Path) -> tuple[bool, str]:
    """The full test suite of the clone, against the clone's own code: its `src/` goes first
    on the path, ahead of the live clone's install this process runs from."""
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    done = subprocess.run(
        TEST_COMMAND, cwd=root, env=env, capture_output=True, text=True, check=False,
        timeout=30 * 60,
    )  # fmt: skip
    return done.returncode == 0, (done.stdout + done.stderr).strip()[-1500:]


def allowed(path: str) -> bool:
    return any(fnmatch(path, pattern) for pattern in ALLOWED)


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def read_log(cfg: config.Config) -> list[dict[str, Any]]:
    path = cfg.data / LOG
    if not path.exists():
        return []
    runs: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["runs"]
    return runs


def _log(cfg: config.Config, today: date, outcome: Outcome) -> None:
    runs = read_log(cfg)
    runs.append({"date": today.isoformat(), **outcome.__dict__})
    path = cfg.data / LOG
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"runs": runs}, indent=2, ensure_ascii=False) + "\n", "utf-8")


def _last(text: str) -> tuple[str, str]:
    for line in reversed(text.strip().splitlines()):
        found = re.match(r"\s*(SUMMARY|NOTHING):\s*(.+)", line)
        if found:
            return found.group(1), found.group(2).strip()
    return "", ""


def _judge(root: Path, base: str, answer: str, check: Check) -> tuple[Outcome | None, str]:
    """None and the task id when the commit may go on; else the outcome that stops it."""
    kind, said = _last(answer)
    commits = _git(root, "rev-list", "--count", f"{base}..HEAD").stdout.strip()
    if commits in ("", "0"):
        why = said if kind == "NOTHING" else "агент нічого не закомітив"
        return Outcome("nothing", f"Удосконалення навчання сьогодні нема: {why}"), ""
    files = _git(root, "diff", "--name-only", f"{base}..HEAD").stdout.split()
    bad = [f for f in files if not allowed(f)]
    if bad:
        return Outcome("refused", f"Удосконалення навчання відкинув: зачіпало {', '.join(bad)}"), ""
    if _git(root, "status", "--porcelain").stdout.strip():
        return Outcome(
            "refused", "Удосконалення навчання відкинув: лишились незакомічені зміни"
        ), ""
    diff = _git(root, "diff", f"{base}..HEAD", "--", "docs/03-tasks.md").stdout
    task = re.search(r"^\+### (T\d+)\b", diff, re.MULTILINE)
    if not task:
        return Outcome("refused", "Удосконалення навчання відкинув: нема задачі в 03-tasks"), ""
    passed, output = check(root)
    if not passed:
        tail = output.strip().splitlines()[-1:] or ["?"]
        return Outcome(
            "refused", f"Удосконалення навчання відкинув: тести впали ({tail[0][:150]})"
        ), ""
    return None, task.group(1)


def run(
    cfg: config.Config,
    today: date,
    hub: Hub,
    agent: Agent = claude,
    check: Check = clone_tests,
    origin: str | None = None,
    live: Path | None = config.REPO_ROOT,
) -> Outcome:
    """One daily run, logged; the outcome with its line for him."""
    push = origin or _git(config.REPO_ROOT, "remote", "get-url", "--push", "origin").stdout.strip()
    origin = origin or _git(config.REPO_ROOT, "remote", "get-url", "origin").stdout.strip()
    with tempfile.TemporaryDirectory(prefix="producer-improve-") as work:
        root = Path(work) / "producer"
        cloned = subprocess.run(
            ["git", "clone", "-q", origin, str(root)], capture_output=True, text=True
        )
        if cloned.returncode != 0:
            outcome = Outcome(
                "failed", f"Удосконалення навчання не почалось: {cloned.stderr[:200]}"
            )
            _log(cfg, today, outcome)
            return outcome
        _git(root, "remote", "set-url", "--push", "origin", push)  # the live clone's (SSH)
        base = _git(root, "rev-parse", "HEAD").stdout.strip()
        branch = f"feat/improve-{today.isoformat()}"
        _git(root, "switch", "-q", "-c", branch)
        prompt = PROMPT.read_text(encoding="utf-8").format(
            data=cfg.data, today=today.isoformat(), allowed=", ".join(ALLOWED)
        )
        try:
            answer = agent(prompt, root)
        except (ApplyError, subprocess.TimeoutExpired, OSError) as error:
            outcome = Outcome("failed", f"Удосконалення навчання не вдалось: {str(error)[:200]}")
            _log(cfg, today, outcome)
            return outcome
        free = FREE_MARK in answer
        stop, task = _judge(root, base, answer, check)
        if stop is not None:
            stop = _via(stop, free)
            _log(cfg, today, stop)
            return stop
        named = f"feat/{task}-improve-learning"
        _git(root, "branch", "-m", named)
        title = _git(root, "log", "-1", "--format=%s").stdout.strip()
        outcome = _via(_ship(root, hub, named, title, _last(answer)[1], task), free)
        _log(cfg, today, outcome)
    if outcome.status == "merged" and live is not None:
        _pull_live(live)
    return outcome


def _via(outcome: Outcome, free: bool) -> Outcome:
    """The line names the free router when it, not Claude, did the run (T38)."""
    if not free:
        return outcome
    line = f"{outcome.line} (зробив замінник FreeLLMAPI: Claude на ліміті)"
    return Outcome(outcome.status, line, outcome.task, outcome.pr)


def _ship(root: Path, hub: Hub, branch: str, title: str, said: str, task: str) -> Outcome:
    pushed = _git(root, "push", "-q", "-f", "-u", "origin", branch)  # a rerun: the branch is ours
    if pushed.returncode != 0:
        return Outcome("failed", f"Удосконалення {task} не запушено: {pushed.stderr[:200]}", task)
    body = f"Daily learning run (T34): {title}.\n\n{said}\n\n🤖 Generated with Claude Code"
    try:
        pr = hub.open_pr(REPO, branch, title, body)
        why = hub.wait_green(REPO, pr)
        if why is not None:
            hub.close(REPO, pr, f"CI is not green: {why}")
            return Outcome("refused", f"Удосконалення {task} закрив: CI не зелений", task, pr)
        hub.merge(REPO, pr)
    except ApplyError as error:
        return Outcome("failed", f"Удосконалення {task}: {str(error)[:200]}", task)
    return Outcome("merged", f"Удосконалив навчання ({task}): {said} {pr}", task, pr)


def _pull_live(live: Path) -> None:
    """The live clone takes the merged code when it is clean; else the next run does."""
    if not _git(live, "status", "--porcelain").stdout.strip():
        _git(live, "pull", "-q", "--rebase")
