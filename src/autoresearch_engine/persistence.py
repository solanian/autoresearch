from __future__ import annotations

import json
from pathlib import Path
import shutil
from datetime import datetime, timezone

from autoresearch_engine.state import AutoresearchGraphState, GraphMetric


def _slug(value: str) -> str:
    normalized = "".join(ch.lower() if ch.isalnum() else "-" for ch in value).strip("-")
    while "--" in normalized:
        normalized = normalized.replace("--", "-")
    return normalized or "run"


def ensure_state_paths(state: AutoresearchGraphState) -> AutoresearchGraphState:
    if state.state_file and state.ledger_file:
        return state
    run_root = Path(state.repo_path) / ".autoresearch" / "runs" / f"{state.mode}-{_slug(state.run_tag or 'default')}"
    run_root.mkdir(parents=True, exist_ok=True)
    state.state_file = str(run_root / "state.json")
    state.ledger_file = str(run_root / "ledger.jsonl")
    return state


def save_state(state: AutoresearchGraphState) -> None:
    ensure_state_paths(state)
    output = Path(state.state_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(state.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def artifact_root(state: AutoresearchGraphState) -> Path:
    ensure_state_paths(state)
    return Path(state.state_file).parent / "artifacts"


def snapshot_artifacts(state: AutoresearchGraphState, label: str | None = None) -> dict[str, str]:
    root = artifact_root(state)
    root.mkdir(parents=True, exist_ok=True)
    index = max(state.iteration, 0)
    name = label or f"iter-{index:04d}"
    snapshot_dir = root / name
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    recorded: dict[str, str] = {"snapshot_dir": str(snapshot_dir)}
    if state.run_log and Path(state.run_log).exists():
        target = snapshot_dir / "run.log"
        shutil.copy2(state.run_log, target)
        recorded["run_log"] = str(target)
    if state.result_file and Path(state.result_file).exists():
        target = snapshot_dir / "result.json"
        shutil.copy2(state.result_file, target)
        recorded["result_file"] = str(target)

    summary_target = snapshot_dir / "summary.json"
    summary_payload = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "phase": state.phase,
        "iteration": state.iteration,
        "last_decision": state.last_decision,
        "baseline_commit": state.baseline_commit,
        "last_kept_commit": state.last_kept_commit,
        "candidate_commit": state.candidate_commit,
        "workspace_path": state.workspace_path,
        "primary_metric": state.primary_metric.to_dict(),
        "last_summary": state.last_summary,
        "errors": state.errors,
        "artifacts": recorded,
    }
    summary_target.write_text(json.dumps(summary_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    recorded["summary"] = str(summary_target)
    return recorded


def append_ledger_entry(state: AutoresearchGraphState, kind: str) -> None:
    ensure_state_paths(state)
    output = Path(state.ledger_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "phase": state.phase,
        "next_node": state.next_node,
        "iteration": state.iteration,
        "last_decision": state.last_decision,
        "baseline_commit": state.baseline_commit,
        "last_kept_commit": state.last_kept_commit,
        "candidate_commit": state.candidate_commit,
        "workspace_path": state.workspace_path,
        "primary_metric": state.primary_metric.to_dict(),
        "last_summary": state.last_summary,
        "stop_reason": state.stop_reason,
        "artifacts": state.artifacts,
        "errors": state.errors,
    }
    with output.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")


def load_state(path: str | Path) -> AutoresearchGraphState:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    metric = raw.get("primary_metric") or {}
    return AutoresearchGraphState(
        mode=raw.get("mode", "compat"),
        phase=raw.get("phase", "intake"),
        next_node=raw.get("next_node", "setup"),
        repo_path=raw.get("repo_path", "."),
        run_root=raw.get("run_root", ""),
        run_tag=raw.get("run_tag", ""),
        branch_name=raw.get("branch_name", ""),
        iteration=raw.get("iteration", 0),
        baseline_commit=raw.get("baseline_commit"),
        last_kept_commit=raw.get("last_kept_commit"),
        candidate_commit=raw.get("candidate_commit"),
        max_iterations=raw.get("max_iterations", 1),
        results_file=raw.get("results_file", ""),
        ledger_file=raw.get("ledger_file", ""),
        state_file=raw.get("state_file", ""),
        run_log=raw.get("run_log", ""),
        result_file=raw.get("result_file", ""),
        primary_metric=GraphMetric(
            name=metric.get("name", ""),
            direction=metric.get("direction", "minimize"),
            value=metric.get("value"),
        ),
        last_summary=raw.get("last_summary"),
        last_decision=raw.get("last_decision"),
        consecutive_crashes=raw.get("consecutive_crashes", 0),
        consecutive_noops=raw.get("consecutive_noops", 0),
        stop_reason=raw.get("stop_reason"),
        project_config=raw.get("project_config"),
        mission_text=raw.get("mission_text"),
        program_text=raw.get("program_text"),
        missing_fields=list(raw.get("missing_fields", [])),
        user_answers=dict(raw.get("user_answers", {})),
        artifacts=dict(raw.get("artifacts", {})),
        errors=list(raw.get("errors", [])),
        adapter_payload=dict(raw.get("adapter_payload", {})),
    )
