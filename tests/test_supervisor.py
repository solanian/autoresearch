from __future__ import annotations

import os
from pathlib import Path
import json
import shutil
import subprocess

from autoresearch_engine.persistence import load_state
from autoresearch_engine.supervisor import create_supervisor_state, run_execution_supervisor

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
    (repo / "emit_metrics.sh").write_text(
        "#!/usr/bin/env sh\nif grep -q candidate train.py; then\n  printf 'val_bpb:          1.100000\\n'\nelse\n  printf 'val_bpb:          1.000000\\n'\nfi\nprintf 'peak_vram_mb:     1024.0\\n'\n",
        encoding="utf-8",
    )
    (repo / "emit_metrics.sh").chmod(0o755)
    _git(repo, "add", "train.py", "emit_metrics.sh")
    _git(repo, "commit", "-m", "initial")
    return repo


def test_run_execution_supervisor_completes_compat_run(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    state = create_supervisor_state(
        repo_path=str(repo),
        mode="compat",
        run_tag="mar5",
        max_iterations=1,
        user_answers={
            "base_branch": "master",
            "results_file": "results.tsv",
            "run_log": "run.log",
            "run_command": "./emit_metrics.sh",
            "baseline_description": "baseline",
            "description": "worse candidate",
            "timeout_sec": 600,
            "mutation_command": "cat > train.py <<'EOF'\nprint('candidate')\nEOF",
            "commit_message": "candidate",
            "metric_name": "val_bpb",
            "metric_direction": "minimize",
        },
    )

    result = run_execution_supervisor(initial_state=state)

    assert result.status in {"completed", "stopped"}
    saved = load_state(result.state_file)
    assert saved.last_decision == "discard"


def test_run_execution_supervisor_retry_limit_on_invalid_state_file(tmp_path: Path) -> None:
    state_file = tmp_path / "missing-state.json"
    try:
        run_execution_supervisor(state_file=state_file)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("expected FileNotFoundError for missing state file")


def test_run_execution_supervisor_reports_failure_on_lock_conflict(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    state = create_supervisor_state(
        repo_path=str(repo),
        mode="compat",
        run_tag="mar5",
        max_iterations=1,
        user_answers={"base_branch": "master"},
    )
    from autoresearch_engine.runtime import execution_lock

    with execution_lock(state):
        result = run_execution_supervisor(initial_state=state)

    assert result.status == "failed"
    assert result.stop_reason == "supervisor_error"


def test_run_execution_supervisor_triggers_meta_review_for_generic(tmp_path: Path) -> None:
    repo = tmp_path / "generic-repo"
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "train.py").write_text("print('baseline')\n", encoding="utf-8")
    (repo / "run_experiment.sh").write_text(
        "#!/usr/bin/env sh\nmkdir -p artifacts\nif grep -q candidate train.py; then\ncat > artifacts/result.json <<'EOF'\n{\"primary_metric\": {\"name\": \"val_bpb\", \"value\": 1.1, \"direction\": \"minimize\"}}\nEOF\nelse\ncat > artifacts/result.json <<'EOF'\n{\"primary_metric\": {\"name\": \"val_bpb\", \"value\": 1.0, \"direction\": \"minimize\"}}\nEOF\nfi\n",
        encoding="utf-8",
    )
    (repo / "run_experiment.sh").chmod(0o755)
    (repo / "project.yaml").write_text(
        """
schema_version: 1
project:
  name: generic-demo
runner:
  command: ./run_experiment.sh
  runtime: local
evaluation:
  result_file: artifacts/result.json
  primary_metric:
    name: val_bpb
    direction: minimize
""".strip()
        + "\n",
        encoding="utf-8",
    )
    (repo / "mission.md").write_text("# Mission\n\nGoal\n- Lower val_bpb\n", encoding="utf-8")
    _git(repo, "add", "train.py", "run_experiment.sh", "project.yaml", "mission.md")
    _git(repo, "commit", "-m", "initial")

    state = create_supervisor_state(
        repo_path=str(repo),
        mode="generic",
        run_tag="run-001",
        max_iterations=1,
        user_answers={
            "project_config_path": str(repo / "project.yaml"),
            "run_log": "artifacts/run.log",
            "mutation_command": "cat > train.py <<'EOF'\nprint('candidate')\nEOF",
            "commit_message": "candidate",
            "metric_name": "val_bpb",
            "metric_direction": "minimize",
            "project_name": "generic-demo",
            "enable_meta_loop": True,
            "meta_every_n_iterations": 1,
        },
    )

    result = run_execution_supervisor(initial_state=state)

    assert result.status in {"completed", "stopped"}
    assert (repo / "meta_feedback.md").exists()
    assert (repo / "meta_patch.json").exists()
