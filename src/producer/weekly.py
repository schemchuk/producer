"""The weekly quality run (T07, ADR 002): numbers -> findings -> a short Telegram report.

Run by the systemd user timer from the live clone. The data clone's new files are committed
and pushed to the private data repo, so the director reads them and a run rolls back with
`git revert`. A run that fails still reports, with the reason.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from brain.claude import ClaudeAuthError, ClaudeError

from producer import bot, config, contracts, findings, numbers, quality

KINDS = {
    "early-drop": "втрата на старті",
    "boundary-drop": "падіння на межі",
    "rewatch": "дивляться ще раз",
    "weak-finish": "слабкий фінал",
}
SURE = {"low": "низька", "medium": "середня", "high": "висока"}
WHAT = {"beat_id": "біт", "shot_id": "кадр", "line_id": "репліка"}
MAX_LINES = 10


@dataclass
class Outcome:
    text: str
    ok: bool


def _line(item: dict[str, Any]) -> str:
    moment = item["moment"]
    target = ", ".join(f"{WHAT[k]} {v}" for k, v in item["target"].items())
    return (
        f"• {item['source']['video_id']} {moment['start_s']:g}–{moment['end_s']:g} с, {target}: "
        f"{KINDS.get(item['rule'], item['rule'])} (впевненість {SURE[item['confidence']]})"
    )


def report(run: findings.Run, numbers_report: numbers.Report) -> str:
    lines = ["Якість відео за тиждень."]
    for name, ids in sorted(numbers_report.read.items()):
        lines.append(f"{name}: прочитав {len(ids)} відео.")
    for name, n in run.not_enough.items():
        lines.append(f"{name}: замало даних ({n} відео з кривою утримання, треба 5).")
    if run.findings:
        lines.append(f"Знахідок: {len(run.findings)}, усі передано режисеру.")
        lines += [_line(item) for item in run.findings[:MAX_LINES]]
        if len(run.findings) > MAX_LINES:
            lines.append(f"…і ще {len(run.findings) - MAX_LINES} у файлі.")
    else:
        lines.append("Знахідок нема.")
    for skipped in numbers_report.skipped:
        lines.append(f"Пропустив файл {skipped.path.name}: він не відповідає stats/v1.")
    return "\n".join(lines)


def commit_data(
    cfg: config.Config,
    when: datetime,
    folders: tuple[str, ...] = ("findings", "records"),
    run: str = "weekly quality run",
) -> str | None:
    """Commit and push the run's files in the data clone; the reason when it failed."""

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(cfg.data), *args], capture_output=True, text=True, check=False
        )

    present = [name for name in folders if (cfg.data / name).is_dir()]
    if present:
        git("add", "--", *present)
    if git("diff", "--cached", "--quiet").returncode == 0:
        return None
    done = git("commit", "-q", "-m", f"data: {run} {when:%Y-%m-%d}")
    if done.returncode != 0:
        return f"commit: {done.stderr.strip()[:200]}"
    pushed = git("push", "-q")
    if pushed.returncode != 0:
        return f"push: {pushed.stderr.strip()[:200]}"
    return None


def run(cfg: config.Config, asker: findings.Asker, now: datetime | None = None) -> Outcome:
    now = now or datetime.now(UTC)
    try:
        numbers_report = numbers.refresh(cfg)
        found = findings.run(cfg, asker, now=now)
    except ClaudeAuthError as error:
        return Outcome(f"Щотижнева перевірка якості не відбулася. {error}", ok=False)
    except (config.ConfigError, quality.RulesError, ClaudeError, contracts.ContractError) as error:
        return Outcome(f"Щотижнева перевірка якості не вдалася: {error}", ok=False)
    text = report(found, numbers_report)
    problem = commit_data(cfg, now)
    if problem:
        text += f"\nНе зміг зберегти дані в репо: {problem}"
    return Outcome(text, ok=problem is None)


def main(chat: bot.Chat | None = None, asker: findings.Asker | None = None) -> int:
    """Run once and report to Telegram; exit 1 when the run failed."""
    try:
        cfg = config.load()
    except config.ConfigError as error:
        outcome = Outcome(f"Щотижнева перевірка якості не вдалася: {error}", ok=False)
    else:
        outcome = run(cfg, asker or findings.claude())
    if chat is None:
        from brain.telegram import Telegram

        with Telegram(bot.load_config()) as telegram:
            bot.send_report(telegram, outcome.text)
    else:
        bot.send_report(chat, outcome.text)
    print(outcome.text)
    return 0 if outcome.ok else 1
