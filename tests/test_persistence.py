from __future__ import annotations

from pathlib import Path

from autoresearch_engine.persistence import append_ledger_entry, ensure_state_paths, load_state, save_state
from autoresearch_engine.state import create_initial_state


def test_save_and_load_state_roundtrip(tmp_path: Path) -> None:
    state = create_initial_state(mode="compat", phase="setup", repo_path=str(tmp_path))
    state.run_tag = "mar5"
    state.branch_name = "autoresearch/mar5"
    state.primary_metric.name = "val_bpb"
    state.primary_metric.value = 1.0
    ensure_state_paths(state)
    save_state(state)

    loaded = load_state(state.state_file)

    assert loaded.mode == "compat"
    assert loaded.branch_name == "autoresearch/mar5"
    assert loaded.primary_metric.value == 1.0


def test_append_ledger_entry_writes_jsonl(tmp_path: Path) -> None:
    state = create_initial_state(mode="generic", phase="record", repo_path=str(tmp_path))
    state.run_tag = "run-001"
    state.last_decision = "keep"
    state.iteration = 1
    ensure_state_paths(state)

    append_ledger_entry(state, "record")

    lines = Path(state.ledger_file).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert '"kind": "record"' in lines[0]
