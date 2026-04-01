from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import yaml

from autoresearch_engine.execution import run_shell_command


@dataclass(slots=True)
class GenericRunSummary:
    primary_metric_name: str
    primary_metric_direction: str
    primary_metric_value: float | None
    status: str
    raw_result: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "primary_metric_name": self.primary_metric_name,
            "primary_metric_direction": self.primary_metric_direction,
            "primary_metric_value": self.primary_metric_value,
            "status": self.status,
            "raw_result": self.raw_result,
        }


def load_project_config(path: str | Path) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def load_result_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_generic_command(
    repo_path: str | Path,
    command: str,
    log_file: str | Path,
    timeout_sec: int,
    *,
    runtime: str = "local",
    working_dir: str = ".",
    environment: dict[str, str] | None = None,
    docker: dict[str, Any] | None = None,
) -> str:
    return run_shell_command(
        repo_path,
        command,
        log_file,
        timeout_sec,
        runtime=runtime,
        working_dir=working_dir,
        environment=environment,
        docker=docker,
    )


def summarize_result(config: dict[str, Any], result: dict[str, Any], status: str) -> GenericRunSummary:
    metric_cfg = config["evaluation"]["primary_metric"]
    primary = result.get("primary_metric", {})
    return GenericRunSummary(
        primary_metric_name=metric_cfg["name"],
        primary_metric_direction=metric_cfg["direction"],
        primary_metric_value=primary.get("value"),
        status=status,
        raw_result=result,
    )


def normalize_project_config(config: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(config)
    normalized.setdefault("schema_version", 1)
    normalized.setdefault("project", {})
    normalized.setdefault("source", {})
    normalized.setdefault("workspace", {})
    normalized.setdefault("prepare", {})
    normalized.setdefault("runner", {})
    normalized.setdefault("evaluation", {})
    normalized.setdefault("policy", {})

    normalized["project"].setdefault("name", "project")
    normalized["project"].setdefault("description", "")

    normalized["source"].setdefault("type", "local")
    normalized["source"].setdefault("default_branch", "main")

    normalized["workspace"].setdefault("checkout_strategy", "inplace")
    normalized["workspace"].setdefault("editable_paths", ["src/**"])
    normalized["workspace"].setdefault("protected_paths", ["README.md"])
    normalized["workspace"].setdefault("root_dir", "workspace")
    normalized["workspace"].setdefault("artifact_dir", "artifacts")

    normalized["prepare"].setdefault("commands", [])
    normalized["prepare"].setdefault("required", True)

    normalized["workspace"].setdefault("loop_venv", {})
    normalized["workspace"]["loop_venv"].setdefault("path", ".autoresearch/loop-venv")

    normalized["runner"].setdefault("command", "")
    normalized["runner"].setdefault("working_dir", ".")
    normalized["runner"].setdefault("timeout_sec", 600)
    normalized["runner"].setdefault("runtime", "docker")
    normalized["runner"].setdefault("environment", {})
    normalized["runner"].setdefault("docker", {})
    normalized["runner"]["docker"].setdefault("image", "python:3.12-slim")
    normalized["runner"]["docker"].setdefault("mount_path", "/workspace")
    normalized["runner"]["docker"].setdefault("mount_workspace", True)
    normalized["runner"]["docker"].setdefault("use_host_user", True)
    normalized["runner"]["docker"].setdefault("run_args", [])
    normalized["runner"]["docker"].setdefault("environment", {})

    normalized["evaluation"].setdefault("mode", "json_file")
    normalized["evaluation"].setdefault("result_file", "artifacts/result.json")
    normalized["evaluation"].setdefault("primary_metric", {})
    normalized["evaluation"]["primary_metric"].setdefault("name", "primary_metric")
    normalized["evaluation"]["primary_metric"].setdefault("direction", "minimize")

    normalized["policy"].setdefault("baseline_required", True)
    normalized["policy"].setdefault("keep_rule", "improve_primary_metric")
    normalized["policy"].setdefault("retry_on_crash", 1)
    normalized["policy"].setdefault("max_consecutive_failures", 5)
    normalized["policy"].setdefault("max_consecutive_noops", 3)
    normalized["policy"].setdefault("reset_on_discard", True)
    normalized["policy"].setdefault("commit_on_keep", True)
    return normalized
