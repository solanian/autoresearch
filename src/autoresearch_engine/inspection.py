from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from autoresearch_engine.persistence import load_state


def read_ledger(path: str | Path) -> list[dict[str, Any]]:
    ledger_path = Path(path)
    if not ledger_path.exists():
        return []
    entries: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entries.append(json.loads(line))
    return entries


def inspect_state(path: str | Path) -> dict[str, Any]:
    state = load_state(path)
    return {
        "mode": state.mode,
        "phase": state.phase,
        "next_node": state.next_node,
        "run_tag": state.run_tag,
        "branch_name": state.branch_name,
        "iteration": state.iteration,
        "last_decision": state.last_decision,
        "stop_reason": state.stop_reason,
        "state_file": state.state_file,
        "ledger_file": state.ledger_file,
        "artifacts": state.artifacts,
        "errors": state.errors,
    }


def inspect_ledger(path: str | Path, *, limit: int = 10, kind: str | None = None) -> dict[str, Any]:
    entries = read_ledger(path)
    if kind:
        entries = [entry for entry in entries if entry.get("kind") == kind]
    sliced = entries[-limit:]
    return {
        "count": len(sliced),
        "entries": sliced,
    }


def inspect_artifacts(snapshot_dir: str | Path) -> dict[str, Any]:
    snapshot = Path(snapshot_dir)
    if not snapshot.exists():
        raise FileNotFoundError(snapshot)
    summary_path = snapshot / "summary.json"
    payload = {
        "snapshot_dir": str(snapshot),
        "files": sorted(item.name for item in snapshot.iterdir()),
    }
    if summary_path.exists():
        payload["summary"] = json.loads(summary_path.read_text(encoding="utf-8"))
    return payload


def compare_history(path: str | Path, *, limit: int = 10) -> dict[str, Any]:
    entries = read_ledger(path)
    records = [entry for entry in entries if entry.get("kind") == "record"]
    recent = records[-limit:]
    metric_values = [
        entry.get("primary_metric", {}).get("value")
        for entry in recent
        if entry.get("primary_metric", {}).get("value") is not None
    ]
    return {
        "count": len(recent),
        "recent": recent,
        "best_metric": min(metric_values) if metric_values else None,
        "worst_metric": max(metric_values) if metric_values else None,
    }
