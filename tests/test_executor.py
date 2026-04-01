from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess

from autoresearch_engine.policy import assess_simplicity
from autoresearch_engine.executor import compat_run, compat_setup, current_branch, short_head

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
    repo = tmp_path / "repo"
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir()
    _git(repo, "init", "-b", "master")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "train.py").write_text("print('baseline')\n", encoding="utf-8")
    _git(repo, "add", "train.py")
    _git(repo, "commit", "-m", "initial")
    return repo


def test_compat_setup_creates_branch_and_results_file(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)

    result = compat_setup(repo, "Mar 5")

    assert result.branch_name == "autoresearch/mar5"
    assert current_branch(repo) == "autoresearch/mar5"
    assert Path(result.results_file).read_text(encoding="utf-8").startswith(
        "commit\tval_bpb\tmemory_gb\tstatus\tdescription\n"
    )


def test_compat_run_baseline_keeps_current_head(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    compat_setup(repo, "mar5")

    head_before = short_head(repo)
    result = compat_run(
        repo,
        description="baseline",
        run_command="python -c \"print('val_bpb:          1.000000'); print('peak_vram_mb:     1024.0')\"",
        baseline=True,
    )

    assert result.decision == "keep"
    assert result.candidate_commit == head_before
    assert short_head(repo) == head_before


def test_compat_run_discard_resets_to_parent_commit(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    compat_setup(repo, "mar5")
    compat_run(
        repo,
        description="baseline",
        run_command="python -c \"print('val_bpb:          1.000000'); print('peak_vram_mb:     1024.0')\"",
        baseline=True,
    )

    baseline_head = short_head(repo)
    (repo / "train.py").write_text("print('candidate')\n", encoding="utf-8")
    _git(repo, "add", "train.py")
    _git(repo, "commit", "-m", "candidate")

    result = compat_run(
        repo,
        description="worse candidate",
        run_command="python -c \"print('val_bpb:          1.100000'); print('peak_vram_mb:     1024.0')\"",
        baseline=False,
    )

    assert result.decision == "discard"
    assert short_head(repo) == baseline_head


def test_compat_run_rejects_prepare_py_edit_and_resets(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "prepare.py").write_text("print('prepare')\n", encoding="utf-8")
    _git(repo, "add", "prepare.py")
    _git(repo, "commit", "-m", "add prepare")
    compat_setup(repo, "mar5")
    compat_run(
        repo,
        description="baseline",
        run_command="python -c \"print('val_bpb:          1.000000'); print('peak_vram_mb:     1024.0')\"",
        baseline=True,
    )
    baseline_head = short_head(repo)

    (repo / "prepare.py").write_text("print('mutated prepare')\n", encoding="utf-8")
    _git(repo, "add", "prepare.py")
    _git(repo, "commit", "-m", "bad candidate")

    result = compat_run(
        repo,
        description="bad candidate",
        run_command="python -c \"print('val_bpb:          0.900000'); print('peak_vram_mb:     1024.0')\"",
        baseline=False,
    )

    assert result.status == "crash"
    assert result.decision == "discard"
    assert result.violation_reason == "compat_violation_protected_paths:prepare.py"
    assert short_head(repo) == baseline_head
    assert "crash\tbad candidate" in (repo / "results.tsv").read_text(encoding="utf-8")
    assert result.program_feedback_file is not None
    assert Path(result.program_feedback_file).exists()
    assert "only `train.py` is editable" in Path(result.program_feedback_file).read_text(encoding="utf-8")


def test_assess_simplicity_rejects_large_expansion_for_tiny_gain(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "train.py").write_text("print('baseline')\n" + ("x = 1\n" * 30), encoding="utf-8")
    _git(repo, "add", "train.py")
    _git(repo, "commit", "-m", "expanded")

    baseline_commit = _git(repo, "rev-parse", "HEAD^")
    assessment = assess_simplicity(
        repo,
        base_commit=baseline_commit,
        previous_best=1.0,
        current_value=0.9995,
    )

    assert assessment.reject_due_to_complexity
    assert assessment.reason == "small_gain_too_complex"
