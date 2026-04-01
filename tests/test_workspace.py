from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess

from autoresearch_engine.workspace import prepare_workspace

_TEST_ROOT = Path(__file__).resolve().parents[1]


def _git(repo: Path, *args: str) -> str:
    os.chdir(_TEST_ROOT)
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "source"
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial")
    return repo


def test_prepare_workspace_inplace_returns_source_repo(tmp_path: Path) -> None:
    source = _init_repo(tmp_path)

    workspace = prepare_workspace(
        source_repo=source,
        run_root=tmp_path / "runs",
        project_name="demo",
        run_id="run-001",
        checkout_strategy="inplace",
        default_branch="main",
    )

    assert workspace.workspace_path == str(source.resolve())
    assert workspace.checkout_strategy == "inplace"


def test_prepare_workspace_clone_creates_isolated_copy(tmp_path: Path) -> None:
    source = _init_repo(tmp_path)

    workspace = prepare_workspace(
        source_repo=source,
        run_root=tmp_path / "runs",
        project_name="demo",
        run_id="run-001",
        checkout_strategy="clone",
        default_branch="main",
    )

    workspace_path = Path(workspace.workspace_path)
    assert workspace_path.exists()
    assert workspace_path != source
    assert (workspace_path / "file.txt").read_text(encoding="utf-8") == "hello\n"


def test_prepare_workspace_worktree_creates_branch(tmp_path: Path) -> None:
    source = _init_repo(tmp_path)

    workspace = prepare_workspace(
        source_repo=source,
        run_root=tmp_path / "runs",
        project_name="demo",
        run_id="run-001",
        checkout_strategy="worktree",
        default_branch="main",
    )

    workspace_path = Path(workspace.workspace_path)
    assert workspace_path.exists()
    branch = _git(workspace_path, "branch", "--show-current")
    assert branch == "autoresearch/run-001"
