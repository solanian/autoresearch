from __future__ import annotations

from autoresearch_engine.layout import build_run_layout


def test_build_run_layout_normalizes_project_name() -> None:
    layout = build_run_layout("runs", "Demo Project", "run-001")

    assert layout.project_name == "demo-project"
    assert layout.run_dir.endswith("runs/demo-project/run-001")
    assert layout.workspace_dir.endswith("runs/demo-project/run-001/workspace")
    assert layout.artifacts_dir.endswith("runs/demo-project/run-001/artifacts")
    assert layout.ledger_file.endswith("runs/demo-project/run-001/ledger.jsonl")
    assert layout.state_file.endswith("runs/demo-project/run-001/state.json")
