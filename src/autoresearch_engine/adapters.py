from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import subprocess
from typing import Protocol

from autoresearch_engine.compat import parse_run_log_summary_file
from autoresearch_engine.executor import compat_run, compat_setup
from autoresearch_engine.generic import load_project_config, load_result_json, normalize_project_config, run_generic_command, summarize_result
from autoresearch_engine.layout import build_run_layout
from autoresearch_engine.state import AutoresearchGraphState
from autoresearch_engine.workspace import prepare_workspace, resolve_source_repo


class GraphAdapter(Protocol):
    mode: str

    def setup(self, state: AutoresearchGraphState) -> dict:
        ...

    def run_baseline(self, state: AutoresearchGraphState) -> dict:
        ...

    def run_candidate(self, state: AutoresearchGraphState) -> dict:
        ...


class CompatAdapter:
    mode = "compat"

    def setup(self, state: AutoresearchGraphState) -> dict:
        result = compat_setup(
            repo_path=state.repo_path,
            run_tag=state.run_tag,
            base_branch=state.user_answers.get("base_branch", "master"),
            results_file=state.user_answers.get("results_file", "results.tsv"),
            branch_prefix=state.user_answers.get("branch_prefix", "autoresearch"),
        )
        return result.to_dict()

    def run_baseline(self, state: AutoresearchGraphState) -> dict:
        result = compat_run(
            repo_path=state.repo_path,
            description=state.user_answers.get("baseline_description", "baseline"),
            run_command=state.user_answers.get("run_command", "uv run train.py"),
            run_log=state.user_answers.get("run_log", "run.log"),
            results_file=state.user_answers.get("results_file", "results.tsv"),
            timeout_sec=int(state.user_answers.get("timeout_sec", 600)),
            baseline=True,
        )
        payload = result.to_dict()
        payload["summary"] = parse_run_log_summary_file(payload["run_log"]).to_dict()
        return payload

    def run_candidate(self, state: AutoresearchGraphState) -> dict:
        result = compat_run(
            repo_path=state.repo_path,
            description=state.user_answers.get("description", "candidate"),
            run_command=state.user_answers.get("run_command", "uv run train.py"),
            run_log=state.user_answers.get("run_log", "run.log"),
            results_file=state.user_answers.get("results_file", "results.tsv"),
            timeout_sec=int(state.user_answers.get("timeout_sec", 600)),
            baseline=False,
        )
        payload = result.to_dict()
        payload["summary"] = parse_run_log_summary_file(payload["run_log"]).to_dict()
        return payload


class GenericAdapter:
    mode = "generic"

    def setup(self, state: AutoresearchGraphState) -> dict:
        project_config_path = state.user_answers.get("project_config_path", str(Path(state.repo_path) / "project.yaml"))
        config = normalize_project_config(load_project_config(project_config_path))
        layout = build_run_layout(
            root=state.run_root or "runs",
            project_name=config["project"]["name"],
            run_id=state.run_tag or "run-001",
        )
        source_repo = resolve_source_repo(config, state.repo_path)
        workspace = prepare_workspace(
            source_repo=source_repo,
            run_root=state.run_root or "runs",
            project_name=config["project"]["name"],
            run_id=state.run_tag or "run-001",
            checkout_strategy=config["workspace"]["checkout_strategy"],
            default_branch=config["source"]["default_branch"],
            branch_prefix=state.user_answers.get("branch_prefix", "autoresearch"),
        )
        workspace_root = Path(workspace.workspace_path)
        result_file = str(workspace_root / config["evaluation"]["result_file"])
        run_log = str(workspace_root / state.user_answers.get("run_log", "artifacts/run.log"))
        payload = layout.to_dict()
        payload["project_config"] = config
        payload["results_file"] = result_file
        payload["run_log"] = run_log
        payload["workspace_path"] = workspace.workspace_path
        payload["workspace"] = workspace.to_dict()
        payload["head_commit"] = self._short_head(workspace.workspace_path)
        return payload

    def run_baseline(self, state: AutoresearchGraphState) -> dict:
        config = state.project_config or self._load_config(state)
        repo_path = state.workspace_path or state.repo_path
        run_log = Path(repo_path) / state.user_answers.get("run_log", "artifacts/run.log")
        runner = config["runner"]
        docker_config = dict(runner.get("docker", {}))
        docker_environment = {str(key): str(value) for key, value in docker_config.pop("environment", {}).items()}
        runner_environment = {str(key): str(value) for key, value in runner.get("environment", {}).items()}
        status = run_generic_command(
            repo_path,
            runner["command"],
            run_log,
            int(runner.get("timeout_sec", 600)),
            runtime=runner.get("runtime", "docker"),
            working_dir=runner.get("working_dir", "."),
            environment={**runner_environment, **docker_environment},
            docker=docker_config,
        )
        result = load_result_json(Path(repo_path) / config["evaluation"]["result_file"])
        summary = summarize_result(config, result, status)
        return {
            "branch_name": self._current_branch(repo_path),
            "base_commit": self._full_head(repo_path),
            "candidate_commit": self._short_head(repo_path),
            "decision": "keep",
            "status": "keep",
            "summary": summary.to_dict(),
            "run_log": str(run_log),
            "result_file": str(Path(repo_path) / config["evaluation"]["result_file"]),
        }

    def run_candidate(self, state: AutoresearchGraphState) -> dict:
        config = state.project_config or self._load_config(state)
        repo_path = state.workspace_path or state.repo_path
        run_log = Path(repo_path) / state.user_answers.get("run_log", "artifacts/run.log")
        base_commit = self._parent_commit(repo_path)
        if base_commit is None:
            raise RuntimeError("generic candidate run requires a parent commit")

        runner = config["runner"]
        docker_config = dict(runner.get("docker", {}))
        docker_environment = {str(key): str(value) for key, value in docker_config.pop("environment", {}).items()}
        runner_environment = {str(key): str(value) for key, value in runner.get("environment", {}).items()}
        status = run_generic_command(
            repo_path,
            runner["command"],
            run_log,
            int(runner.get("timeout_sec", 600)),
            runtime=runner.get("runtime", "docker"),
            working_dir=runner.get("working_dir", "."),
            environment={**runner_environment, **docker_environment},
            docker=docker_config,
        )
        result = load_result_json(Path(repo_path) / config["evaluation"]["result_file"])
        summary = summarize_result(config, result, status)

        previous_best = state.primary_metric.value
        current_value = summary.primary_metric_value
        direction = summary.primary_metric_direction
        improved = (
            current_value is not None
            and previous_best is not None
            and ((direction == "minimize" and current_value < previous_best) or (direction == "maximize" and current_value > previous_best))
        )
        decision = "keep" if improved else "discard"
        if decision == "discard":
            self._git(repo_path, "reset", "--hard", base_commit)

        return {
            "branch_name": self._current_branch(repo_path),
            "base_commit": base_commit,
            "candidate_commit": self._short_head(repo_path) if decision == "keep" else self._short_head(repo_path, ref="ORIG_HEAD"),
            "decision": decision,
            "status": "keep" if improved else "discard",
            "summary": summary.to_dict(),
            "run_log": str(run_log),
            "result_file": str(Path(repo_path) / config["evaluation"]["result_file"]),
        }

    def _load_config(self, state: AutoresearchGraphState) -> dict:
        project_config_path = state.user_answers.get("project_config_path", str(Path(state.repo_path) / "project.yaml"))
        return normalize_project_config(load_project_config(project_config_path))

    def _git(self, repo_path: str | Path, *args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_path,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def _short_head(self, repo_path: str | Path, ref: str = "HEAD") -> str:
        return self._git(repo_path, "rev-parse", "--short=7", ref)

    def _full_head(self, repo_path: str | Path, ref: str = "HEAD") -> str:
        return self._git(repo_path, "rev-parse", ref)

    def _current_branch(self, repo_path: str | Path) -> str:
        return self._git(repo_path, "branch", "--show-current")

    def _parent_commit(self, repo_path: str | Path, ref: str = "HEAD") -> str | None:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", f"{ref}^"],
            cwd=repo_path,
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()


def get_adapter(mode: str) -> GraphAdapter:
    if mode == "compat":
        return CompatAdapter()
    if mode == "generic":
        return GenericAdapter()
    raise ValueError(f"unsupported mode: {mode}")
