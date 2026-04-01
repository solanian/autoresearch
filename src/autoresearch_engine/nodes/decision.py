from __future__ import annotations

from autoresearch_engine.persistence import append_ledger_entry, snapshot_artifacts
from autoresearch_engine.policy import evaluate_runtime_policy
from autoresearch_engine.state import AutoresearchGraphState


def decide_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "decide"
    if state.last_decision == "noop":
        state.next_node = "stop_check"
        append_ledger_entry(state, "decide")
        return state
    state.last_decision = state.adapter_payload.get("decision")
    state.next_node = "apply"
    append_ledger_entry(state, "decide")
    return state


def apply_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "apply"
    decision = state.adapter_payload.get("decision")
    if state.last_decision == "noop":
        state.next_node = "stop_check"
        append_ledger_entry(state, "apply")
        return state
    if decision == "keep":
        state.last_kept_commit = state.adapter_payload.get("candidate_commit", state.last_kept_commit)
    elif decision == "discard":
        state.last_kept_commit = state.adapter_payload.get("base_commit", state.last_kept_commit)
    state.next_node = "record"
    append_ledger_entry(state, "apply")
    return state


def record_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "record"
    if state.results_file:
        state.artifacts["results_file"] = state.results_file
    if state.run_log:
        state.artifacts["run_log"] = state.run_log
    state.artifacts.update(snapshot_artifacts(state))
    state.iteration += 1
    state.next_node = "stop_check"
    append_ledger_entry(state, "record")
    return state


def stop_check_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "stop_check"
    decision = state.last_decision
    if decision == "crash":
        state.consecutive_crashes += 1
    else:
        state.consecutive_crashes = 0
    if decision == "noop":
        state.consecutive_noops += 1
    else:
        state.consecutive_noops = 0
    policy = evaluate_runtime_policy(
        last_decision=decision,
        consecutive_crashes=state.consecutive_crashes,
        consecutive_noops=state.consecutive_noops,
        iteration=state.iteration,
        max_iterations=state.max_iterations,
        last_metric=state.primary_metric.value,
        best_metric=state.primary_metric.value if state.last_decision == "keep" else None,
        plateau_margin=float(state.user_answers.get("plateau_margin", 0.0005)),
        enable_human_approval=bool(state.user_answers.get("enable_human_approval", False)),
        require_approval_delta=float(state.user_answers.get("require_approval_delta", 0.01)),
    )
    if policy.require_human_approval:
        state.stop_reason = "approval_required"
    elif policy.stop_reason:
        state.stop_reason = policy.stop_reason
    state.next_node = "mutate" if not state.stop_reason and state.iteration < state.max_iterations else "__end__"
    append_ledger_entry(state, "stop_check")
    return state
