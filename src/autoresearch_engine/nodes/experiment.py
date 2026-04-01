from __future__ import annotations

import subprocess

from autoresearch_engine.adapters import get_adapter
from autoresearch_engine.persistence import append_ledger_entry
from autoresearch_engine.state import AutoresearchGraphState


def mutate_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "mutate"
    state.next_node = "commit"
    mutation_command = state.user_answers.get("mutation_command")
    repo_path = state.workspace_path or state.repo_path
    if mutation_command:
        result = subprocess.run(
            mutation_command,
            cwd=repo_path,
            shell=True,
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            state.errors.append(result.stderr.strip() or f"mutation command failed: {mutation_command}")
            state.stop_reason = "mutation_failed"
    append_ledger_entry(state, "mutate")
    return state


def commit_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "commit"
    repo_path = state.workspace_path or state.repo_path
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    if not status.stdout.strip():
        state.candidate_commit = None
        state.last_decision = "noop"
        state.next_node = "stop_check"
        append_ledger_entry(state, "commit")
        return state

    subprocess.run(["git", "add", "-u"], cwd=repo_path, check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "commit", "-m", state.user_answers.get("commit_message", "autoresearch candidate")],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    result = subprocess.run(
        ["git", "rev-parse", "--short=7", "HEAD"],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    state.candidate_commit = result.stdout.strip()
    state.next_node = "run"
    append_ledger_entry(state, "commit")
    return state


def run_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    if state.last_decision == "noop":
        state.phase = "run"
        state.next_node = "stop_check"
        append_ledger_entry(state, "run")
        return state
    adapter = get_adapter(state.mode)
    payload = adapter.run_candidate(state)
    state.adapter_payload = payload
    state.phase = "run"
    state.next_node = "parse"
    state.run_log = payload.get("run_log", state.run_log)
    state.result_file = payload.get("result_file", state.result_file)
    append_ledger_entry(state, "run")
    return state


def parse_node(state: AutoresearchGraphState) -> AutoresearchGraphState:
    state.phase = "parse"
    if state.last_decision == "noop":
        state.next_node = "stop_check"
        append_ledger_entry(state, "parse")
        return state
    summary = state.adapter_payload.get("summary", {})
    state.last_summary = summary
    state.primary_metric.name = state.user_answers.get("metric_name", "val_bpb")
    state.primary_metric.direction = state.user_answers.get("metric_direction", "minimize")
    state.primary_metric.value = summary.get("val_bpb", summary.get("primary_metric_value"))
    state.next_node = "decide"
    append_ledger_entry(state, "parse")
    return state
