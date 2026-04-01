from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import yaml

from autoresearch_engine.graph import compile_intake_graph
from autoresearch_engine.state import AutoresearchGraphState, create_initial_state, state_from_dict


PromptFn = Callable[[str], str]


@dataclass(slots=True)
class IntakeArtifacts:
    project_config_path: str
    mission_path: str
    program_path: str | None


QUESTIONS: dict[str, str] = {
    "project_name": "Project name",
    "project_description": "Project description",
    "run_command": "Single-run experiment command",
    "metric_name": "Primary metric name",
    "metric_direction": "Metric direction (minimize|maximize)",
    "goal": "Research goal",
    "constraints": "Key constraints",
    "timeout_sec": "Timeout in seconds",
    "docker_image": "Docker image for experiment runs",
}


def prompt_for_missing_fields(missing_fields: list[str], prompt_fn: PromptFn = input) -> dict[str, str]:
    answers: dict[str, str] = {}
    for field in missing_fields:
        prompt = QUESTIONS.get(field, field)
        answers[field] = prompt_fn(f"{prompt}: ").strip()
    return answers


def _project_config_path(repo_path: str | Path) -> Path:
    return Path(repo_path) / "project.yaml"


def _mission_path(repo_path: str | Path) -> Path:
    return Path(repo_path) / "mission.md"


def _program_path(repo_path: str | Path) -> Path:
    return Path(repo_path) / "program.md"


def write_project_config(path: str | Path, project_config: dict) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(yaml.safe_dump(project_config, sort_keys=False, allow_unicode=True), encoding="utf-8")


def write_text_file(path: str | Path, content: str) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content.rstrip() + "\n", encoding="utf-8")


def build_artifacts(repo_path: str | Path, state: AutoresearchGraphState) -> IntakeArtifacts:
    project_config_path = _project_config_path(repo_path)
    mission_path = _mission_path(repo_path)
    program_path = _program_path(repo_path) if state.mode == "compat" else None

    if not state.project_config:
        raise RuntimeError("project_config is missing after intake")
    if not state.mission_text:
        raise RuntimeError("mission text is missing after intake")

    write_project_config(project_config_path, state.project_config)
    write_text_file(mission_path, state.mission_text)
    if program_path and state.program_text:
        write_text_file(program_path, state.program_text)

    return IntakeArtifacts(
        project_config_path=str(project_config_path),
        mission_path=str(mission_path),
        program_path=str(program_path) if program_path else None,
    )


def run_intake_session(
    *,
    repo_path: str | Path,
    mode: str,
    initial_answers: dict[str, str] | None = None,
    prompt_fn: PromptFn = input,
) -> tuple[AutoresearchGraphState, IntakeArtifacts]:
    graph = compile_intake_graph()
    state = create_initial_state(mode=mode, repo_path=str(repo_path))
    if initial_answers:
        state.user_answers.update(initial_answers)

    while True:
        result = graph.invoke(state.to_dict())
        state = state_from_dict(result)
        if state.phase == "intake_complete":
            artifacts = build_artifacts(repo_path, state)
            return state, artifacts
        if state.phase != "await_user_input":
            raise RuntimeError(f"unexpected intake phase: {state.phase}")
        answers = prompt_for_missing_fields(state.missing_fields, prompt_fn=prompt_fn)
        state.user_answers.update(answers)
