from __future__ import annotations

import json
from pathlib import Path

from autoresearch_engine.intake import prompt_for_missing_fields, run_intake_session


def test_prompt_for_missing_fields_collects_answers() -> None:
    answers = iter(["demo", "./run.sh", "val_bpb", "minimize"])

    collected = prompt_for_missing_fields(
        ["project_name", "run_command", "metric_name", "metric_direction"],
        prompt_fn=lambda _prompt: next(answers),
    )

    assert collected["project_name"] == "demo"
    assert collected["run_command"] == "./run.sh"


def test_run_intake_session_writes_generic_files(tmp_path: Path) -> None:
    state, artifacts = run_intake_session(
        repo_path=tmp_path,
        mode="generic",
        initial_answers={
            "project_name": "demo",
            "project_description": "demo project",
            "run_command": "./run.sh",
            "metric_name": "val_bpb",
            "metric_direction": "minimize",
            "goal": "Lower val_bpb",
            "constraints": "No new dependencies",
        },
        prompt_fn=lambda _prompt: "",
    )

    assert state.phase == "intake_complete"
    assert Path(artifacts.project_config_path).exists()
    assert Path(artifacts.mission_path).exists()
    project_config = Path(artifacts.project_config_path).read_text(encoding="utf-8")
    assert "name: demo" in project_config
    assert artifacts.program_path is None


def test_run_intake_session_writes_program_for_compat(tmp_path: Path) -> None:
    state, artifacts = run_intake_session(
        repo_path=tmp_path,
        mode="compat",
        initial_answers={
            "project_name": "demo",
            "project_description": "compat project",
            "run_command": "./run.sh",
            "metric_name": "val_bpb",
            "metric_direction": "minimize",
            "base_branch": "main",
            "timeout_sec": 900,
            "editable_paths": ["train.py"],
            "protected_paths": ["prepare.py", "pyproject.toml"],
            "soft_constraints": [
                "VRAM is a soft constraint.",
                "Prefer simple wins.",
            ],
        },
        prompt_fn=lambda _prompt: "placeholder",
    )

    assert state.phase == "intake_complete"
    assert artifacts.program_path is not None
    assert Path(artifacts.program_path).exists()
    program = Path(artifacts.program_path).read_text(encoding="utf-8")
    assert "# autoresearch" in program
    assert "configured base branch `main`" in program
    assert "Command: `./run.sh > run.log 2>&1`" in program
    assert "Primary metric: `val_bpb`" in program
    assert "Do NOT modify `prepare.py`" in program
    assert "VRAM is a soft constraint." in program
