from __future__ import annotations

from pathlib import Path
import json

from autoresearch_engine.persistence import append_ledger_entry, ensure_state_paths, snapshot_artifacts
from autoresearch_engine.state import create_initial_state


def test_snapshot_artifacts_copies_run_log_and_result(tmp_path: Path) -> None:
    state = create_initial_state(mode="generic", phase="record", repo_path=str(tmp_path))
    state.run_tag = "run-001"
    state.iteration = 1
    state.run_log = str(tmp_path / "run.log")
    state.result_file = str(tmp_path / "result.json")
    Path(state.run_log).write_text("hello\n", encoding="utf-8")
    Path(state.result_file).write_text('{"ok": true}\n', encoding="utf-8")
    ensure_state_paths(state)

    recorded = snapshot_artifacts(state)

    assert Path(recorded["run_log"]).exists()
    assert Path(recorded["result_file"]).exists()
    summary = json.loads(Path(recorded["summary"]).read_text(encoding="utf-8"))
    assert summary["iteration"] == 1


def test_append_ledger_entry_includes_summary_and_workspace(tmp_path: Path) -> None:
    state = create_initial_state(mode="generic", phase="record", repo_path=str(tmp_path))
    state.run_tag = "run-001"
    state.workspace_path = "/tmp/workspace"
    state.last_summary = {"score": 1.0}
    ensure_state_paths(state)

    append_ledger_entry(state, "record")

    entry = json.loads(Path(state.ledger_file).read_text(encoding="utf-8").splitlines()[0])
    assert entry["workspace_path"] == "/tmp/workspace"
    assert entry["last_summary"] == {"score": 1.0}
