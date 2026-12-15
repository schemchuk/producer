"""scripts/sync-mains.sh: every neighbour's local main level with origin/main (T37)."""

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "sync-mains.sh"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(repo: Path, message: str, name: str = "f.txt") -> None:
    path = repo / name
    path.write_text(path.read_text() + message + "\n" if path.exists() else message + "\n")
    git(repo, "add", name)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", message)


def pair(tmp: Path, name: str) -> tuple[Path, Path]:
    """A bare origin and a clone named `name` with one commit on main."""
    origin = tmp / f"{name}.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    seed = tmp / f"{name}-seed"
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True)
    git(seed, "switch", "-qc", "main")
    commit(seed, "start")
    git(seed, "push", "-q", "origin", "main")
    clone = tmp / name
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True)
    return seed, clone


def run(*repos: Path) -> str:
    return subprocess.run(
        ["bash", str(SCRIPT), *map(str, repos)],
        check=True,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            **{
                f"GIT_{w}_{k}": v
                for w in ("AUTHOR", "COMMITTER")
                for k, v in (("NAME", "t"), ("EMAIL", "t@t"))
            },
        },
    ).stdout


def level(repo: Path) -> bool:
    return git(repo, "rev-parse", "main") == git(repo, "rev-parse", "origin/main")


def test_all_level_says_so(tmp_path: Path) -> None:
    _, clone = pair(tmp_path, "a")
    assert run(clone).strip() == "mains: all level"


def test_behind_and_clean_is_fast_forwarded(tmp_path: Path) -> None:
    seed, clone = pair(tmp_path, "a")
    commit(seed, "docs: new")
    git(seed, "push", "-q", "origin", "main")
    out = run(clone)
    assert "a: fast-forwarded 1" in out
    assert level(clone)


def test_behind_on_a_task_branch_moves_main_without_switching(tmp_path: Path) -> None:
    seed, clone = pair(tmp_path, "a")
    git(clone, "switch", "-qc", "feat/x")
    commit(seed, "docs: new")
    git(seed, "push", "-q", "origin", "main")
    out = run(clone)
    assert "main not checked out" in out
    assert level(clone)
    assert git(clone, "branch", "--show-current") == "feat/x"


def test_behind_with_uncommitted_changes_is_left_alone(tmp_path: Path) -> None:
    seed, clone = pair(tmp_path, "a")
    commit(seed, "docs: new")
    git(seed, "push", "-q", "origin", "main")
    (clone / "f.txt").write_text("dirty\n")
    out = run(clone)
    assert "uncommitted changes" in out
    assert not level(clone)


def test_content_commits_are_merged_and_pushed(tmp_path: Path) -> None:
    seed, clone = pair(tmp_path, "a")
    commit(clone, "content: episode 001", "c.txt")
    commit(seed, "docs: task")
    git(seed, "push", "-q", "origin", "main")
    out = run(clone)
    assert "pushed" in out and "merged 1 from origin" in out
    assert level(clone)


def test_other_commits_ahead_are_not_pushed(tmp_path: Path) -> None:
    _, clone = pair(tmp_path, "a")
    commit(clone, "feat: work that wants a PR")
    out = run(clone)
    assert "take them to a PR" in out
    assert not level(clone)


def test_the_brain_is_never_pushed(tmp_path: Path) -> None:
    _, clone = pair(tmp_path, "brain")
    commit(clone, "content: something")
    out = run(clone)
    assert "never pushes there" in out
    assert not level(clone)
