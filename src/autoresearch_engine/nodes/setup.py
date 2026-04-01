from __future__ import annotations

from autoresearch_engine.adapters import get_adapter
from autoresearch_engine.persistence import append_ledger_entry, ensure_state_paths
from autoresearch_engine.state import AutoresearchGraphState


def setup_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    adapter = get_adapter(state.mode)
    payload = adapter.setup(state)
    state.adapter_payload = payload
    state.phase = "setup"
    state.next_node = "baseline"
    state.branch_name = payload.get("branch_name", state.branch_name)
    state.workspace_path = payload.get("workspace_path", state.workspace_path)
    state.results_file = payload.get("results_file", state.results_file)
    state.run_root = payload.get("run_dir", state.run_root)
    state.ledger_file = payload.get("ledger_file", state.ledger_file)
    state.state_file = payload.get("state_file", state.state_file)
    state.project_config = payload.get("project_config", state.project_config)
    state.baseline_commit = payload.get("head_commit", state.baseline_commit)
    state.last_kept_commit = payload.get("head_commit", state.last_kept_commit)
    state.run_log = payload.get("run_log", state.run_log)
    ensure_state_paths(state)
    append_ledger_entry(state, "setup")
    return state


def baseline_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    adapter = get_adapter(state.mode)
    payload = adapter.run_baseline(state)
    state.adapter_payload = payload
    state.phase = "baseline"
    state.next_node = "mutate"
    state.last_summary = payload.get("summary")
    state.last_decision = payload.get("decision")
    state.last_kept_commit = payload.get("candidate_commit", state.last_kept_commit)
    summary = payload.get("summary", {})
    state.primary_metric.name = state.user_answers.get("metric_name", "val_bpb")
    state.primary_metric.direction = state.user_answers.get("metric_direction", "minimize")
    state.primary_metric.value = summary.get("val_bpb", summary.get("primary_metric_value"))
    state.run_log = payload.get("run_log", state.run_log)
    append_ledger_entry(state, "baseline")
    return state
