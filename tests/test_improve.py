import subprocess
from datetime import date
from pathlib import Path

import pytest

from producer import config, improve

TODAY = date(2026, 12, 15)
TASKS = "# Tasks\n\n### T33 — old\n\n## His steps\n"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


@pytest.fixture
def origin(tmp_path: Path) -> str:
    seed = tmp_path / "seed"
    (seed / "docs").mkdir(parents=True)
    (seed / "src" / "producer").mkdir(parents=True)
    (seed / "docs" / "03-tasks.md").write_text(TASKS)
    (seed / "src" / "producer" / "learn.py").write_text("X = 1\n")
    (seed / "CLAUDE.md").write_text("rules\n")
    _git(tmp_path, "init", "-q", "-b", "main", str(seed))
    _git(seed, "config", "user.email", "t@example.com")
    _git(seed, "config", "user.name", "t")
    _git(seed, "add", ".")
    _git(seed, "commit", "-q", "-m", "init")
    bare = tmp_path / "origin.git"
    _git(tmp_path, "clone", "-q", "--bare", str(seed), str(bare))
    return str(bare)


class Hub:
    def __init__(self, green: bool = True) -> None:
        self.green, self.merged, self.closed = green, False, False

    def open_pr(self, repo: str, branch: str, title: str, body: str) -> str:
        self.branch = branch
        return "https://github.com/x/pull/1"

    def wait_green(self, repo: str, pr: str) -> str | None:
        return None if self.green else "test: fail"

    def merge(self, repo: str, pr: str) -> None:
        self.merged = True

    def close(self, repo: str, pr: str, why: str) -> None:
        self.closed = True


def _agent(files: dict[str, str], last: str = "SUMMARY: тепер вчиться краще"):  # type: ignore[no-untyped-def]
    def run(prompt: str, root: Path) -> str:
        assert "learning run 2026-12-15" in prompt
        for name, text in files.items():
            (root / name).write_text(text)
        if files:
            _git(root, "-c", "user.email=t@e.com", "-c", "user.name=t", "add", ".")
            _git(
                root,
                "-c",
                "user.email=t@e.com",
                "-c",
                "user.name=t",
                "commit",
                "-qm",
                "feat(T34): x",
            )
        return f"work...\n{last}\n"

    return run


def _cfg(tmp_path: Path) -> config.Config:
    (tmp_path / "data").mkdir(exist_ok=True)
    return config.Config(data=tmp_path / "data", projects=())


GOOD = {"docs/03-tasks.md": TASKS.replace("## His", "### T34 — new\n\n## His"),
        "src/producer/learn.py": "X = 2\n"}  # fmt: skip


def _ok(root: Path) -> tuple[bool, str]:
    return True, "1 passed"


def test_a_good_change_is_pushed_merged_and_logged(tmp_path: Path, origin: str) -> None:
    hub, cfg = Hub(), _cfg(tmp_path)
    out = improve.run(cfg, TODAY, hub, _agent(GOOD), _ok, origin, live=None)
    assert (out.status, out.task, hub.merged) == ("merged", "T34", True)
    pushed = subprocess.run(["git", "-C", origin, "branch", "--list", "feat/T34-improve-learning"],
                            capture_output=True, text=True).stdout  # fmt: skip
    assert pushed.strip(), "pushed to the given origin, nowhere else"
    assert hub.branch == "feat/T34-improve-learning" and "тепер вчиться краще" in out.line
    assert improve.read_log(cfg)[0]["status"] == "merged"


def test_a_file_outside_the_learning_is_refused(tmp_path: Path, origin: str) -> None:
    hub = Hub()
    out = improve.run(_cfg(tmp_path), TODAY, hub, _agent({**GOOD, "CLAUDE.md": "x\n"}), _ok,
                      origin, live=None)  # fmt: skip
    assert out.status == "refused" and "CLAUDE.md" in out.line and not hub.merged


def test_no_task_no_merge(tmp_path: Path, origin: str) -> None:
    out = improve.run(_cfg(tmp_path), TODAY, Hub(), _agent({"src/producer/learn.py": "X = 3\n"}),
                      _ok, origin, live=None)  # fmt: skip
    assert out.status == "refused" and "03-tasks" in out.line


def test_failing_tests_or_red_ci_stop_it(tmp_path: Path, origin: str) -> None:
    out = improve.run(_cfg(tmp_path), TODAY, Hub(), _agent(GOOD), lambda r: (False, "1 failed"),
                      origin, live=None)  # fmt: skip
    assert out.status == "refused" and "тести впали" in out.line
    hub = Hub(green=False)
    out = improve.run(_cfg(tmp_path), TODAY, hub, _agent(GOOD), _ok, origin, live=None)
    assert out.status == "refused" and hub.closed and not hub.merged


def test_nothing_found_is_said_plainly(tmp_path: Path, origin: str) -> None:
    out = improve.run(_cfg(tmp_path), TODAY, Hub(), _agent({}, "NOTHING: усе вже вчиться"),
                      _ok, origin, live=None)  # fmt: skip
    assert out.status == "nothing" and "усе вже вчиться" in out.line


def test_the_prompt_never_allows_the_guards() -> None:
    for path in ("knowledge/gate.yaml", "knowledge/sources.yaml", "knowledge/learning.yaml",
                 "knowledge/learn.yaml", "deploy/producer-improve.service", "CLAUDE.md",
                 ".github/workflows/ci.yml", "prompts/improve-learning.md", "src/producer/his.py",
                 "src/producer/improve.py", "src/producer/gate.py"):  # fmt: skip
        assert not improve.allowed(path), path
    assert "{data}" in improve.PROMPT.read_text() and "{allowed}" in improve.PROMPT.read_text()


def test_the_clone_is_tested_against_its_own_code(tmp_path: Path) -> None:
    root = tmp_path / "clone"
    (root / "src" / "producer").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src" / "producer" / "__init__.py").write_text("")
    (root / "src" / "producer" / "only_in_the_clone.py").write_text("X = 1\n")
    (root / "tests" / "test_x.py").write_text(
        "from producer.only_in_the_clone import X\n\n\ndef test_x() -> None:\n    assert X == 1\n"
    )
    passed, output = improve.clone_tests(root)
    assert passed, output
