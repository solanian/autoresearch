from __future__ import annotations

from pathlib import Path
import json

from autoresearch_engine.graph import compile_meta_graph
from autoresearch_engine.meta import apply_meta_patch, build_meta_feedback
from autoresearch_engine.meta_policy import guard_meta_patch
from autoresearch_engine.persistence import append_ledger_entry, ensure_state_paths, save_state
from autoresearch_engine.state import create_initial_state


def _seed_history(tmp_path: Path, decisions: list[str] | None = None) -> Path:
    state = create_initial_state(mode="generic", phase="record", repo_path=str(tmp_path))
    state.run_tag = "run-001"
    state.primary_metric.name = "val_bpb"
    ensure_state_paths(state)
    save_state(state)

    decisions = decisions or ["discard", "discard", "keep", "crash", "discard"]
    for index, decision in enumerate(decisions, start=1):
        state.iteration = index
        state.last_decision = decision
        state.primary_metric.value = 1.0 + (0.01 * index)
        append_ledger_entry(state, "record")
    return Path(state.ledger_file)


def test_build_meta_feedback_returns_patch(tmp_path: Path) -> None:
    ledger_file = _seed_history(tmp_path)

    feedback = build_meta_feedback(ledger_file, limit=5)

    assert "patch" in feedback
    assert "reason" in feedback["patch"]
    assert isinstance(feedback["suggestions"], list)


def test_apply_meta_patch_writes_feedback_and_updates_files(tmp_path: Path) -> None:
    ledger_file = _seed_history(tmp_path, decisions=["crash", "crash", "discard", "crash", "discard"])
    project_file = tmp_path / "project.yaml"
    mission_file = tmp_path / "mission.md"
    project_file.write_text(
        """
schema_version: 1
project:
  name: demo
runner:
  command: ./run.sh
evaluation:
  primary_metric:
    name: val_bpb
    direction: minimize
""".strip()
        + "\n",
        encoding="utf-8",
    )
    mission_file.write_text("# Mission\n\nGoal\n- Lower val_bpb\n", encoding="utf-8")

    feedback = build_meta_feedback(ledger_file, limit=5)
    artifacts = apply_meta_patch(repo_path=tmp_path, feedback=feedback)

    assert Path(artifacts["meta_feedback_path"]).exists()
    assert Path(artifacts["meta_patch_path"]).exists()
    assert "Meta Guidance" in mission_file.read_text(encoding="utf-8")
    patch = json.loads(Path(artifacts["meta_patch_path"]).read_text(encoding="utf-8"))
    assert "reason" in patch


def test_guard_meta_patch_limits_policy_keys_and_forbidden_prompt_fields() -> None:
    current = {
        "policy": {
            "retry_on_crash": 2,
            "max_consecutive_noops": 3,
            "plateau_margin": 0.001,
        }
    }
    guarded = guard_meta_patch(
        current,
        {
            "mission_updates": {"mutation_guidance": "be safe"},
            "policy_updates": {
                "retry_on_crash": 10,
                "max_consecutive_noops": 0,
                "plateau_margin": 1.0,
                "runner_command": "forbidden",
            },
            "prompt_updates": {
                "mutation_style": "safe",
                "forbidden_prompt": "x",
            },
            "reason": "test",
        },
    )

    assert len(guarded.policy_updates) <= 2
    assert "runner_command" not in guarded.policy_updates
    assert "forbidden_prompt" not in guarded.prompt_updates


def test_compile_meta_graph_writes_meta_artifacts(tmp_path: Path) -> None:
    ledger_file = _seed_history(tmp_path)
    project_file = tmp_path / "project.yaml"
    mission_file = tmp_path / "mission.md"
    project_file.write_text(
        """
schema_version: 1
project:
  name: demo
runner:
  command: ./run.sh
evaluation:
  primary_metric:
    name: val_bpb
    direction: minimize
""".strip()
        + "\n",
        encoding="utf-8",
    )
    mission_file.write_text("# Mission\n\nGoal\n- Lower val_bpb\n", encoding="utf-8")

    state = create_initial_state(mode="generic", phase="meta_collect", repo_path=str(tmp_path)).to_dict()
    state["state_file"] = str(tmp_path / ".autoresearch" / "runs" / "generic-run-001" / "state.json")
    state["ledger_file"] = str(ledger_file)
    state["next_node"] = "meta_collect"

    graph = compile_meta_graph()
    result = graph.invoke(state)

    assert result["phase"] == "meta_record"
    assert Path(tmp_path / "meta_feedback.md").exists()
    assert Path(tmp_path / "meta_patch.json").exists()
