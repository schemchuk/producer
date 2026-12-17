"""Launch a channel (T14, spec F5, ADR 006): repos, the postpilot PR, his steps one by one.

The plan comes from `knowledge/launch/steps.yaml`. `plan()` only reads; `run()` refuses
unless he said "так" to the channel proposal. Producer steps check before they create, so
a rerun creates nothing twice. His steps go to Telegram one at a time and wait until
`done()` marks them; progress lives in `records/launches/<proposal id>.json` of the data
clone.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from string import Template
from typing import Literal, Protocol

import yaml

from producer import bot, gate
from producer.config import REPO_ROOT

KNOWLEDGE = REPO_ROOT / "knowledge" / "launch"
STEPS = KNOWLEDGE / "steps.yaml"
LAUNCHES = Path("records") / "launches"
OWNER = "schemchuk"
POSTPILOT = f"{OWNER}/postpilot"
CHANNELS = Path.home() / "VS_Code_projects" / "studio" / "channels"
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,29}$")  # postpilot: account `youtube-<slug>`
_TITLE = re.compile(r"^Пропозиція каналу: (?P<name>[^<>\n]{1,60})$", re.MULTILINE)

Who = Literal["producer", "him"]


class LaunchError(Exception):
    """The launch cannot go on; the reason is said in plain words."""


class Run(Protocol):
    def __call__(self, args: Sequence[str], cwd: Path | None = None) -> str: ...


def shell(args: Sequence[str], cwd: Path | None = None) -> str:
    """Run a command (gh, git); its output, or LaunchError with the reason."""
    done = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise LaunchError(f"{' '.join(args[:3])}: {done.stderr.strip()[:300]}")
    return done.stdout


@dataclass(frozen=True)
class Step:
    id: str
    who: Who
    text: str
    link: str | None = None


@dataclass(frozen=True)
class Plan:
    proposal: str
    values: dict[str, str]
    steps: tuple[Step, ...]

    def step(self, step_id: str) -> Step:
        for step in self.steps:
            if step.id == step_id:
                return step
        raise LaunchError(f"no step {step_id!r}; steps: {', '.join(s.id for s in self.steps)}")


def _values(proposal: bot.Proposal, channels: Path, today: str) -> dict[str, str]:
    slug = proposal.id.removeprefix(gate.CHANNEL_PREFIX)
    if not proposal.id.startswith(gate.CHANNEL_PREFIX) or not _SLUG.match(slug):
        raise LaunchError(f"{proposal.id!r} is not a channel proposal with a short latin slug")
    found = _TITLE.search(proposal.text)
    if found is None:
        raise LaunchError(f"{proposal.id}: the page has no 'Пропозиція каналу: <name>' line")
    return {
        "name": found["name"].strip(),
        "slug": slug,
        "owner": OWNER,
        "proposal": proposal.id,
        "code_repo": f"{OWNER}/channel-{slug}",
        "release_repo": f"{OWNER}/{slug}",
        "channel_dir": str(channels / slug),
        "account": f"youtube-{slug}",
        "handle": f"@{slug}",
        "today": today,
    }


def plan(proposal: bot.Proposal, today: str, channels: Path = CHANNELS) -> Plan:
    """The steps for this proposal with every name filled in; reads only."""
    values = _values(proposal, channels, today)
    raw = yaml.safe_load(STEPS.read_text(encoding="utf-8"))
    steps = []
    for item in raw["steps"]:
        text = Template(" ".join(item["text"].split())).substitute(values)
        steps.append(Step(item["id"], item["who"], text, item.get("link")))
    unknown = [s.id for s in steps if s.who == "producer" and s.id not in ACTIONS]
    if unknown or any(s.who not in ("producer", "him") for s in steps):
        raise LaunchError(f"{STEPS}: producer steps without code or a bad 'who': {unknown}")
    return Plan(proposal.id, values, tuple(steps))


def _fill(name: str, values: dict[str, str]) -> str:
    return Template((KNOWLEDGE / name).read_text(encoding="utf-8")).substitute(values)


class State:
    """Which steps are done and which of his steps were sent, in the data clone."""

    def __init__(self, data: Path, proposal: str) -> None:
        self.path = data / LAUNCHES / f"{proposal}.json"
        self.done: dict[str, str] = {}
        self.sent: dict[str, str] = {}
        if self.path.exists():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.done, self.sent = raw.get("done", {}), raw.get("sent", {})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = {"done": self.done, "sent": self.sent}
        self.path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", "utf-8")


def _exists(run: Run, repo: str) -> bool:
    try:
        run(["gh", "repo", "view", repo, "--json", "name"])
    except LaunchError:
        return False
    return True


def _seed(run: Run, repo: str, folder: Path, files: dict[str, str]) -> None:
    """Clone `repo` into `folder` when needed, write missing files, commit and push."""
    if not (folder / ".git").exists():
        run(["gh", "repo", "clone", repo, str(folder)])
    for name, body in files.items():
        path = folder / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
    run(["git", "add", "--", *files], cwd=folder)
    if not run(["git", "status", "--porcelain"], cwd=folder).strip():
        return
    run(["git", "checkout", "-B", "main"], cwd=folder)
    run(["git", "commit", "-q", "-m", "docs: seed the channel from its proposal"], cwd=folder)
    run(["git", "push", "-q", "-u", "origin", "main"], cwd=folder)


def _code_repo(p: Plan, run: Run, proposal: bot.Proposal) -> str:
    v = p.values
    if not _exists(run, v["code_repo"]):
        about = f"Channel «{v['name']}»: private studio repo (by the producer)"
        run(["gh", "repo", "create", v["code_repo"], "--private", "--description", about])
    files = {
        "CLAUDE.md": _fill("CLAUDE.md", v),
        "BRIEF.md": proposal.text.strip() + "\n",
        "docs/STATUS.md": _fill("STATUS.md", v),
    }
    _seed(run, v["code_repo"], Path(v["channel_dir"]), files)
    return v["code_repo"]


def _release_repo(p: Plan, run: Run, proposal: bot.Proposal) -> str:
    v = p.values
    if not _exists(run, v["release_repo"]):
        about = f"Channel «{v['name']}»: finished AI-generated videos, releases for postpilot"
        run(["gh", "repo", "create", v["release_repo"], "--public", "--description", about])
    with tempfile.TemporaryDirectory() as tmp:
        _seed(
            run, v["release_repo"], Path(tmp) / "repo", {"README.md": _fill("README-release.md", v)}
        )
    return v["release_repo"]


def _postpilot_pr(p: Plan, run: Run, proposal: bot.Proposal) -> str:
    v = p.values
    branch = f"chore/register-{v['slug']}"
    found = run(["gh", "pr", "list", "--repo", POSTPILOT, "--head", branch, "--state", "all",
                 "--json", "url", "--jq", ".[0].url"]).strip()  # fmt: skip
    if found:
        return found
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "postpilot"
        run(["gh", "repo", "clone", POSTPILOT, str(folder), "--", "--depth", "1"])
        run(["git", "checkout", "-b", branch], cwd=folder)
        config = folder / "config" / "projects.toml"
        config.write_text(config.read_text(encoding="utf-8") + _fill("postpilot.toml", v), "utf-8")
        run(["git", "commit", "-q", "-am", f"chore: register the channel {v['slug']}"], cwd=folder)
        run(["git", "push", "-q", "-u", "origin", branch], cwd=folder)
        body = (
            f"The producer's channel «{v['name']}» (proposal {v['proposal']}, he said так).\n\n"
            f"Releases from `{v['release_repo']}` to the YouTube brand channel {v['handle']} "
            f"only, approval `tap`, 1 a day. Needs Volodymyr's OK on this PR "
            "(publishing contract).\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"
        )
        return run(["gh", "pr", "create", "--repo", POSTPILOT, "--head", branch,
                    "--title", f"chore: register the channel {v['slug']}", "--body", body],
                   cwd=folder).strip()  # fmt: skip


ACTIONS: dict[str, Callable[[Plan, Run, bot.Proposal], str]] = {
    "code-repo": _code_repo,
    "release-repo": _release_repo,
    "postpilot-pr": _postpilot_pr,
}


def find(data: Path, proposal_id: str) -> bot.Proposal:
    """The proposal as sent; before it is sent, its written page in `proposals/` (a draft)."""
    sent = bot.Store(data).all().get(proposal_id)
    if sent is not None:
        return sent
    pages = sorted((data / "proposals").glob(f"*-{proposal_id}.md"))
    if not pages:
        raise LaunchError(f"no proposal {proposal_id!r}: neither sent nor written")
    text = pages[-1].read_text(encoding="utf-8")
    return bot.Proposal(proposal_id, text, 0, "", status="draft")


def _said_yes(data: Path, proposal_id: str) -> bot.Proposal:
    found = find(data, proposal_id)
    if found.status != bot.YES:
        raise LaunchError(f"{proposal_id}: his answer is {found.status!r}, not {bot.YES!r}")
    return found


def run(
    data: Path,
    proposal_id: str,
    chat: bot.Chat,
    now: datetime,
    act: Run = shell,
    channels: Path = CHANNELS,
) -> tuple[Plan, State]:
    """Do the producer steps in order; send his next step once and stop there."""
    found = _said_yes(data, proposal_id)
    p = plan(found, now.date().isoformat(), channels)
    state = State(data, proposal_id)
    try:
        for step in p.steps:
            if step.id in state.done:
                continue
            if step.who == "producer":
                state.done[step.id] = ACTIONS[step.id](p, act, found)
                continue
            if step.id not in state.sent:
                text = f"Запуск каналу, крок «{step.id}»: {step.text}\n{step.link or ''}".strip()
                bot.ask(
                    chat,
                    bot.Store(data),
                    step_question_id(proposal_id, step.id),
                    f"{text}\nЗробив цей крок?",
                    STEP_ANSWERS,
                    now,
                )
                state.sent[step.id] = now.isoformat(timespec="seconds")
            break
    finally:
        state.save()
    return p, state


STEP_ANSWERS = ("Зробив", "Не виходить, допоможи")


def step_question_id(proposal_id: str, step_id: str) -> str:
    """The id of the question that sends one of his steps (T44): short, one per launch."""
    return f"launch-{step_id}-{hashlib.sha1(proposal_id.encode()).hexdigest()[:8]}"


def done(data: Path, proposal_id: str, step_id: str, now: datetime) -> State:
    """Mark one of his steps done, after its effect was checked."""
    p = plan(_said_yes(data, proposal_id), now.date().isoformat())
    if p.step(step_id).who != "him":
        raise LaunchError(f"{step_id} is the producer's step; it is marked when it is done")
    state = State(data, proposal_id)
    state.done[step_id] = now.isoformat(timespec="seconds")
    state.save()
    return state
