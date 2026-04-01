from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class GraphMetric:
    name: str = ""
    direction: str = "minimize"
    value: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class AutoresearchGraphState:
    mode: str
    phase: str
    next_node: str = "setup"
    repo_path: str = "."
    workspace_path: str = ""
    run_root: str = ""
    run_tag: str = ""
    branch_name: str = ""
    iteration: int = 0
    baseline_commit: str | None = None
    last_kept_commit: str | None = None
    candidate_commit: str | None = None
    max_iterations: int = 1
    results_file: str = ""
    ledger_file: str = ""
    state_file: str = ""
    run_log: str = ""
    result_file: str = ""
    primary_metric: GraphMetric = field(default_factory=GraphMetric)
    last_summary: dict[str, Any] | None = None
    last_decision: str | None = None
    consecutive_crashes: int = 0
    consecutive_noops: int = 0
    stop_reason: str | None = None
    project_config: dict[str, Any] | None = None
    mission_text: str | None = None
    program_text: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    user_answers: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    adapter_payload: dict[str, Any] = field(default_factory=dict)
    meta_payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        return payload


def create_initial_state(
    *,
    mode: str,
    phase: str = "intake",
    repo_path: str = ".",
) -> AutoresearchGraphState:
    return AutoresearchGraphState(mode=mode, phase=phase, repo_path=repo_path)


def state_from_dict(payload: dict[str, Any]) -> AutoresearchGraphState:
    metric = payload.get("primary_metric") or {}
    return AutoresearchGraphState(
        mode=payload.get("mode", "compat"),
        phase=payload.get("phase", "intake"),
        next_node=payload.get("next_node", "setup"),
        repo_path=payload.get("repo_path", "."),
        workspace_path=payload.get("workspace_path", ""),
        run_root=payload.get("run_root", ""),
        run_tag=payload.get("run_tag", ""),
        branch_name=payload.get("branch_name", ""),
        iteration=payload.get("iteration", 0),
        baseline_commit=payload.get("baseline_commit"),
        last_kept_commit=payload.get("last_kept_commit"),
        candidate_commit=payload.get("candidate_commit"),
        max_iterations=payload.get("max_iterations", 1),
        results_file=payload.get("results_file", ""),
        ledger_file=payload.get("ledger_file", ""),
        state_file=payload.get("state_file", ""),
        run_log=payload.get("run_log", ""),
        result_file=payload.get("result_file", ""),
        primary_metric=GraphMetric(
            name=metric.get("name", ""),
            direction=metric.get("direction", "minimize"),
            value=metric.get("value"),
        ),
        last_summary=payload.get("last_summary"),
        last_decision=payload.get("last_decision"),
        consecutive_crashes=payload.get("consecutive_crashes", 0),
        consecutive_noops=payload.get("consecutive_noops", 0),
        stop_reason=payload.get("stop_reason"),
        project_config=payload.get("project_config"),
        mission_text=payload.get("mission_text"),
        program_text=payload.get("program_text"),
        missing_fields=list(payload.get("missing_fields", [])),
        user_answers=dict(payload.get("user_answers", {})),
        artifacts=dict(payload.get("artifacts", {})),
        errors=list(payload.get("errors", [])),
        adapter_payload=dict(payload.get("adapter_payload", {})),
        meta_payload=dict(payload.get("meta_payload", {})),
    )
