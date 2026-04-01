from __future__ import annotations

from pathlib import Path

from autoresearch_engine.meta import (
    MetaInputs,
    analyze_meta_inputs,
    apply_meta_patch,
    build_meta_feedback_from_parts,
    collect_meta_inputs,
    propose_meta_patch,
)
from autoresearch_engine.persistence import append_ledger_entry
from autoresearch_engine.state import AutoresearchGraphState


def meta_collect_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "meta_collect"
    limit = int(state.user_answers.get("meta_every_n_iterations", 5))
    inputs = collect_meta_inputs(
        state_file=state.state_file,
        ledger_file=state.ledger_file,
        project_file=Path(state.repo_path) / "project.yaml",
        mission_file=Path(state.repo_path) / "mission.md",
        limit=limit,
    )
    state.meta_payload["inputs"] = inputs.to_dict()
    state.next_node = "meta_analyze"
    append_ledger_entry(state, "meta_collect")
    return state


def meta_analyze_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "meta_analyze"
    inputs = MetaInputs(**state.meta_payload["inputs"])
    analysis = analyze_meta_inputs(inputs)
    state.meta_payload["analysis"] = analysis
    state.next_node = "meta_propose"
    append_ledger_entry(state, "meta_analyze")
    return state


def meta_propose_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "meta_propose"
    patch = propose_meta_patch(state.meta_payload["analysis"])
    state.meta_payload["patch"] = patch.to_dict()
    state.next_node = "meta_apply"
    append_ledger_entry(state, "meta_propose")
    return state


def meta_apply_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "meta_apply"
    inputs = MetaInputs(**state.meta_payload["inputs"])
    analysis = state.meta_payload["analysis"]
    from autoresearch_engine.meta import MetaPatch
    patch = MetaPatch(**state.meta_payload["patch"])
    feedback = build_meta_feedback_from_parts(inputs, analysis, patch)
    artifacts = apply_meta_patch(repo_path=state.repo_path, feedback=feedback)
    state.meta_payload["artifacts"] = artifacts
    state.next_node = "meta_record"
    append_ledger_entry(state, "meta_apply")
    return state


def meta_record_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "meta_record"
    state.artifacts.update(state.meta_payload.get("artifacts", {}))
    state.next_node = "__end__"
    append_ledger_entry(state, "meta_record")
    return state
