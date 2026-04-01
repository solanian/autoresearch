from __future__ import annotations

from pathlib import Path
import json

from autoresearch_engine.inspection import compare_history, inspect_artifacts, inspect_ledger, inspect_state, read_ledger
from autoresearch_engine.persistence import append_ledger_entry, ensure_state_paths, save_state, snapshot_artifacts
from autoresearch_engine.state import create_initial_state


def _seed_state(tmp_path: Path):
    state = create_initial_state(mode="generic", phase="record", repo_path=str(tmp_path))
    state.run_tag = "run-001"
    state.iteration = 1
    state.last_decision = "keep"
    state.primary_metric.name = "val_bpb"
    state.primary_metric.value = 0.99
    state.run_log = str(tmp_path / "run.log")
    state.result_file = str(tmp_path / "result.json")
    Path(state.run_log).write_text("log\n", encoding="utf-8")
    Path(state.result_file).write_text('{"primary_metric":{"value":0.99}}\n', encoding="utf-8")
    ensure_state_paths(state)
    save_state(state)
    state.artifacts.update(snapshot_artifacts(state))
    append_ledger_entry(state, "record")
    return state


def test_inspect_state_reads_summary(tmp_path: Path) -> None:
    state = _seed_state(tmp_path)

    payload = inspect_state(state.state_file)

    assert payload["iteration"] == 1
    assert payload["last_decision"] == "keep"


def test_read_and_inspect_ledger(tmp_path: Path) -> None:
    state = _seed_state(tmp_path)

    entries = read_ledger(state.ledger_file)
    payload = inspect_ledger(state.ledger_file, limit=5, kind="record")

    assert len(entries) == 1
    assert payload["count"] == 1
    assert payload["entries"][0]["kind"] == "record"


def test_inspect_artifacts_reads_summary_json(tmp_path: Path) -> None:
    state = _seed_state(tmp_path)

    payload = inspect_artifacts(state.artifacts["snapshot_dir"])

    assert "summary.json" in payload["files"]
    assert payload["summary"]["iteration"] == 1


def test_compare_history_returns_best_and_worst_metric(tmp_path: Path) -> None:
    state = _seed_state(tmp_path)

    payload = compare_history(state.ledger_file, limit=5)

    assert payload["count"] == 1
    assert payload["best_metric"] == 0.99
    assert payload["worst_metric"] == 0.99
