from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class ProjectMetadata:
    name: str
    description: str


@dataclass(slots=True)
class SourceConfig:
    type: str
    repo_url: str
    default_branch: str


@dataclass(slots=True)
class WorkspaceConfig:
    checkout_strategy: str
    editable_paths: list[str]
    protected_paths: list[str]
    root_dir: str = "workspace"
    artifact_dir: str = "artifacts"


@dataclass(slots=True)
class PrepareConfig:
    commands: list[str] = field(default_factory=list)
    required: bool = True


@dataclass(slots=True)
class RunnerConfig:
    command: str
    working_dir: str = "."
    timeout_sec: int = 600


@dataclass(slots=True)
class PrimaryMetric:
    name: str
    value: float | None
    direction: str


@dataclass(slots=True)
class EvaluationConfig:
    mode: str
    result_file: str
    primary_metric: PrimaryMetric


@dataclass(slots=True)
class PolicyConfig:
    baseline_required: bool = True
    keep_rule: str = "improve_primary_metric"
    retry_on_crash: int = 1
    max_consecutive_failures: int = 5
    max_consecutive_noops: int = 3
    reset_on_discard: bool = True
    commit_on_keep: bool = True


@dataclass(slots=True)
class ProjectConfig:
    schema_version: int
    project: ProjectMetadata
    source: SourceConfig
    workspace: WorkspaceConfig
    prepare: PrepareConfig
    runner: RunnerConfig
    evaluation: EvaluationConfig
    policy: PolicyConfig

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class IterationReasoning:
    hypothesis: str
    change_summary: str
    expected_effect: str
    outcome_interpretation: str = ""


@dataclass(slots=True)
class IterationRecord:
    iteration: int
    kind: str
    decision: str
    base_commit: str | None
    candidate_commit: str | None
    primary_metric: PrimaryMetric
    reasoning: IterationReasoning
    artifacts: dict[str, str] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RunState:
    run_id: str
    project_name: str
    status: str
    iteration: int
    last_kept_commit: str | None
    best_primary_metric: PrimaryMetric
    consecutive_failures: int = 0
    consecutive_noops: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_state_template(project_name: str, run_id: str) -> RunState:
    return RunState(
        run_id=run_id,
        project_name=project_name,
        status="initialized",
        iteration=0,
        last_kept_commit=None,
        best_primary_metric=PrimaryMetric(
            name="unset",
            value=None,
            direction="minimize",
        ),
    )
