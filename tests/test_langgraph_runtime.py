from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess

from autoresearch_engine.graph import compile_execution_graph, compile_intake_graph
from autoresearch_engine.persistence import load_state
from autoresearch_engine.state import create_initial_state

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


def _init_generic_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "generic-repo"
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "train.py").write_text("print('baseline')\n", encoding="utf-8")
    (repo / "run_experiment.sh").write_text(
        "#!/usr/bin/env sh\nmkdir -p artifacts\ncat > artifacts/result.json <<'EOF'\n{\"primary_metric\": {\"name\": \"val_bpb\", \"value\": 1.0, \"direction\": \"minimize\"}}\nEOF\n",
        encoding="utf-8",
    )
    (repo / "run_experiment.sh").chmod(0o755)
    (repo / "project.yaml").write_text(
        """
schema_version: 1
project:
  name: generic-demo
  description: generic graph runtime test
runner:
  command: ./run_experiment.sh
  runtime: local
  timeout_sec: 600
evaluation:
  result_file: artifacts/result.json
  primary_metric:
    name: val_bpb
    direction: minimize
""".strip()
        + "\n",
        encoding="utf-8",
    )
    _git(repo, "add", "train.py", "run_experiment.sh", "project.yaml")
    _git(repo, "commit", "-m", "initial")
    return repo


def test_compile_intake_graph_runs_to_completion() -> None:
    graph = compile_intake_graph()
    state = create_initial_state(mode="compat").to_dict()
    state["user_answers"] = {
        "project_name": "demo",
        "run_command": "./emit_metrics.sh",
        "metric_name": "val_bpb",
        "metric_direction": "minimize",
    }

    result = graph.invoke(state)

    assert result["phase"] == "intake_complete"
    assert result["project_config"]["project"]["name"] == "demo"


def test_compile_execution_graph_runs_one_iteration_and_discards(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    graph = compile_execution_graph()
    state = create_initial_state(mode="compat", phase="setup", repo_path=str(repo)).to_dict()
    state["run_tag"] = "mar5"
    state["max_iterations"] = 1
    state["user_answers"] = {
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
        "project_name": "demo",
    }

    result = graph.invoke(state)

    assert result["last_decision"] == "discard"
    head_after = _git(repo, "rev-parse", "--short=7", "HEAD")
    assert head_after == result["last_kept_commit"][:7]
    saved = load_state(result["state_file"])
    assert saved.next_node == "__end__"
    results_text = (repo / "results.tsv").read_text(encoding="utf-8")
    assert "keep\tbaseline" in results_text
    assert "discard\tworse candidate" in results_text


def test_compile_execution_graph_runs_generic_mode(tmp_path: Path) -> None:
    repo = _init_generic_repo(tmp_path)
    graph = compile_execution_graph()
    state = create_initial_state(mode="generic", phase="setup", repo_path=str(repo)).to_dict()
    state["run_tag"] = "run-001"
    state["max_iterations"] = 1
    state["user_answers"] = {
        "project_config_path": str(repo / "project.yaml"),
        "run_log": "artifacts/run.log",
        "mutation_command": "cat > train.py <<'EOF'\nprint('candidate')\nEOF\ncat > run_experiment.sh <<'EOF'\n#!/usr/bin/env sh\nmkdir -p artifacts\ncat > artifacts/result.json <<'JSON'\n{\"primary_metric\": {\"name\": \"val_bpb\", \"value\": 1.1, \"direction\": \"minimize\"}}\nJSON\nEOF\nchmod +x run_experiment.sh",
        "commit_message": "candidate",
        "metric_name": "val_bpb",
        "metric_direction": "minimize",
        "project_name": "generic-demo",
    }

    result = graph.invoke(state)

    assert result["last_decision"] == "discard"
    assert result["primary_metric"]["value"] == 1.1
    saved = load_state(result["state_file"])
    assert saved.next_node == "__end__"
