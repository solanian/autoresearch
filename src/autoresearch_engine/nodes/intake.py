from __future__ import annotations

from pathlib import Path
import yaml

from autoresearch_engine.state import AutoresearchGraphState


def load_existing_config_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "intake"
    project_path = Path(state.repo_path) / "project.yaml"
    mission_path = Path(state.repo_path) / "mission.md"
    program_path = Path(state.repo_path) / "program.md"
    state.artifacts["project_config_path"] = str(project_path)
    if project_path.exists():
        config = yaml.safe_load(project_path.read_text(encoding="utf-8")) or {}
        state.project_config = config
        state.user_answers.setdefault("project_name", config.get("project", {}).get("name", ""))
        state.user_answers.setdefault("project_description", config.get("project", {}).get("description", ""))
        runner = config.get("runner", {})
        state.user_answers.setdefault("run_command", runner.get("command", ""))
        state.user_answers.setdefault("timeout_sec", runner.get("timeout_sec", 600))
        state.user_answers.setdefault("runner_runtime", runner.get("runtime", "docker"))
        state.user_answers.setdefault("docker_image", runner.get("docker", {}).get("image", "python:3.12-slim"))
        metric = config.get("evaluation", {}).get("primary_metric", {})
        state.user_answers.setdefault("metric_name", metric.get("name", ""))
        state.user_answers.setdefault("metric_direction", metric.get("direction", "minimize"))
    if mission_path.exists():
        state.mission_text = mission_path.read_text(encoding="utf-8")
    if state.mode == "compat" and program_path.exists():
        state.program_text = program_path.read_text(encoding="utf-8")
    return state


def detect_missing_fields_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    required = [
        "project_name",
        "run_command",
        "metric_name",
        "metric_direction",
    ]
    missing = [field for field in required if not state.user_answers.get(field)]
    state.missing_fields = missing
    return state


def ask_user_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "await_user_input"
    return state


def normalize_answers_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    if "metric_direction" in state.user_answers:
        state.user_answers["metric_direction"] = state.user_answers["metric_direction"].strip().lower()
    if "timeout_sec" in state.user_answers:
        state.user_answers["timeout_sec"] = int(state.user_answers["timeout_sec"])
    return state


def build_project_config_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.project_config = {
        "schema_version": 1,
        "project": {
            "name": state.user_answers.get("project_name", ""),
            "description": state.user_answers.get("project_description", ""),
        },
        "source": {
            "type": state.user_answers.get("source_type", "git"),
            "repo_url": state.user_answers.get("repo_url", ""),
            "default_branch": state.user_answers.get("default_branch", "main"),
        },
        "workspace": {
            "checkout_strategy": state.user_answers.get("checkout_strategy", "clone"),
            "editable_paths": state.user_answers.get("editable_paths", ["src/**"]),
            "protected_paths": state.user_answers.get("protected_paths", ["README.md"]),
            "root_dir": "workspace",
            "artifact_dir": "artifacts",
        },
        "prepare": {
            "commands": state.user_answers.get("prepare_commands", []),
            "required": True,
        },
        "runner": {
            "command": state.user_answers.get("run_command", ""),
            "timeout_sec": state.user_answers.get("timeout_sec", 600),
            "working_dir": ".",
            "runtime": state.user_answers.get("runner_runtime", "docker"),
            "environment": state.user_answers.get("runner_environment", {}),
            "docker": {
                "image": state.user_answers.get("docker_image", "python:3.12-slim"),
                "mount_path": state.user_answers.get("docker_mount_path", "/workspace"),
                "mount_workspace": True,
                "use_host_user": True,
                "run_args": state.user_answers.get("docker_run_args", []),
                "environment": state.user_answers.get("docker_environment", {}),
            },
        },
        "evaluation": {
            "mode": state.user_answers.get("evaluation_mode", "json_file"),
            "result_file": state.user_answers.get("result_file", "artifacts/result.json"),
            "primary_metric": {
                "name": state.user_answers.get("metric_name", ""),
                "direction": state.user_answers.get("metric_direction", "minimize"),
            },
        },
        "policy": {
            "baseline_required": True,
            "keep_rule": "improve_primary_metric",
            "retry_on_crash": state.user_answers.get("retry_on_crash", 1),
            "max_consecutive_failures": state.user_answers.get("max_consecutive_failures", 5),
            "max_consecutive_noops": state.user_answers.get("max_consecutive_noops", 3),
            "reset_on_discard": True,
            "commit_on_keep": True,
        }
    }
    return state


def build_mission_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    if state.mission_text:
        return state
    goal = state.user_answers.get("goal", "Improve the primary metric")
    constraints = state.user_answers.get("constraints", "Follow project constraints")
    state.mission_text = f"# Mission\n\nGoal\n- {goal}\n\nConstraints\n- {constraints}\n"
    return state


def build_program_compat_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    if state.mode != "compat" or state.program_text:
        return state
    base_branch = state.user_answers.get("base_branch", state.user_answers.get("default_branch", "master"))
    run_command = state.user_answers.get("run_command", "uv run train.py")
    metric_name = state.user_answers.get("metric_name", "val_bpb")
    timeout_sec = int(state.user_answers.get("timeout_sec", 600))
    editable_paths = state.user_answers.get("editable_paths", ["train.py"])
    protected_paths = state.user_answers.get(
        "protected_paths",
        ["prepare.py", "pyproject.toml", "uv.lock", "requirements.txt"],
    )
    soft_constraints = state.user_answers.get(
        "soft_constraints",
        [
            "VRAM is a soft constraint: some increase is acceptable for meaningful gains.",
            "All else equal, prefer simpler code over complicated hacks.",
        ],
    )

    editable_text = "\n".join(f"- Modify `{path}`" for path in editable_paths)
    protected_text = "\n".join(f"- Do NOT modify `{path}`" for path in protected_paths)
    soft_text = "\n".join(f"- {item}" for item in soft_constraints)

    state.program_text = f"""# autoresearch

This file is the human-maintained research loop prompt.

## Setup

1. Agree on a run tag and ensure `autoresearch/<tag>` does not already exist.
2. Create the branch from the configured base branch `{base_branch}`.
3. Read the in-scope files for full context.
4. Verify that data and runtime prerequisites already exist.
5. Initialize `results.tsv` with the standard header row.
6. Confirm setup looks good, then begin experimentation.

## Experimentation

Each experiment should follow the original Karpathy loop shape:

1. Inspect current git branch and commit.
2. Edit only the allowed experiment surface.
3. Create a git commit for the candidate.
4. Run the experiment and redirect all output to `run.log`.
   Command: `{run_command} > run.log 2>&1`
5. Read key metrics from `run.log`.
   Primary metric: `{metric_name}`
6. If the run crashed, inspect the tail of the log and decide whether to retry or log a crash.
7. Append a row to `results.tsv`.
8. Keep the commit only if the primary metric improved under the configured policy.
9. Otherwise reset back to the starting commit.

Timeout guidance:

- Expected limit: about {timeout_sec} seconds
- If the run exceeds the budget materially, treat it as a failure.

## Allowed Experiment Surface

{editable_text}

## Protected Surface

{protected_text}

## Soft Constraints

{soft_text}

## Constraints

- Respect protected files and paths from `project.yaml`.
- Do not add dependencies unless explicitly allowed.
- Prefer simple wins over complex hacks.
- Continue autonomously until the user interrupts the run.
"""
    return state


def validate_intake_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    detect_missing_fields_node(state)
    state.phase = "intake_complete" if not state.missing_fields else "await_user_input"
    return state
