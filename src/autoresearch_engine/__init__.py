"""Generic autoresearch engine skeleton."""

from __future__ import annotations

from importlib import import_module
from typing import Any

__version__ = "0.1.0"

_EXPORTS: dict[str, str] = {
    "ResultsRow": "autoresearch_engine.compat",
    "RunLogSummary": "autoresearch_engine.compat",
    "best_kept_val_bpb": "autoresearch_engine.compat",
    "append_results_row": "autoresearch_engine.compat",
    "init_results_tsv": "autoresearch_engine.compat",
    "parse_run_log_summary_file": "autoresearch_engine.compat",
    "parse_run_log_summary_text": "autoresearch_engine.compat",
    "read_results_rows": "autoresearch_engine.compat",
    "EvaluationConfig": "autoresearch_engine.contracts",
    "IterationReasoning": "autoresearch_engine.contracts",
    "IterationRecord": "autoresearch_engine.contracts",
    "PolicyConfig": "autoresearch_engine.contracts",
    "PrepareConfig": "autoresearch_engine.contracts",
    "PrimaryMetric": "autoresearch_engine.contracts",
    "ProjectConfig": "autoresearch_engine.contracts",
    "ProjectMetadata": "autoresearch_engine.contracts",
    "RunState": "autoresearch_engine.contracts",
    "RunnerConfig": "autoresearch_engine.contracts",
    "SourceConfig": "autoresearch_engine.contracts",
    "WorkspaceConfig": "autoresearch_engine.contracts",
    "CompatRunResult": "autoresearch_engine.executor",
    "CompatSetupResult": "autoresearch_engine.executor",
    "compat_run": "autoresearch_engine.executor",
    "compat_setup": "autoresearch_engine.executor",
    "build_execution_graph_spec": "autoresearch_engine.graph",
    "build_intake_graph_spec": "autoresearch_engine.graph",
    "compile_execution_graph": "autoresearch_engine.graph",
    "compile_intake_graph": "autoresearch_engine.graph",
    "compile_meta_graph": "autoresearch_engine.graph",
    "IntakeArtifacts": "autoresearch_engine.intake",
    "prompt_for_missing_fields": "autoresearch_engine.intake",
    "run_intake_session": "autoresearch_engine.intake",
    "write_project_config": "autoresearch_engine.intake",
    "write_text_file": "autoresearch_engine.intake",
    "compare_history": "autoresearch_engine.inspection",
    "inspect_artifacts": "autoresearch_engine.inspection",
    "inspect_ledger": "autoresearch_engine.inspection",
    "inspect_state": "autoresearch_engine.inspection",
    "read_ledger": "autoresearch_engine.inspection",
    "MetaInputs": "autoresearch_engine.meta",
    "MetaPatch": "autoresearch_engine.meta",
    "apply_meta_patch": "autoresearch_engine.meta",
    "build_meta_feedback": "autoresearch_engine.meta",
    "build_meta_feedback_from_parts": "autoresearch_engine.meta",
    "render_meta_feedback_text": "autoresearch_engine.meta",
    "GuardedMetaPatch": "autoresearch_engine.meta_policy",
    "guard_meta_patch": "autoresearch_engine.meta_policy",
    "GenericRunSummary": "autoresearch_engine.generic",
    "load_project_config": "autoresearch_engine.generic",
    "load_result_json": "autoresearch_engine.generic",
    "run_generic_command": "autoresearch_engine.generic",
    "summarize_result": "autoresearch_engine.generic",
    "RunLayout": "autoresearch_engine.layout",
    "build_branch_name": "autoresearch_engine.layout",
    "build_run_layout": "autoresearch_engine.layout",
    "append_ledger_entry": "autoresearch_engine.persistence",
    "ensure_state_paths": "autoresearch_engine.persistence",
    "load_state": "autoresearch_engine.persistence",
    "save_state": "autoresearch_engine.persistence",
    "snapshot_artifacts": "autoresearch_engine.persistence",
    "SupervisorResult": "autoresearch_engine.supervisor",
    "create_supervisor_state": "autoresearch_engine.supervisor",
    "run_execution_supervisor": "autoresearch_engine.supervisor",
    "AutoresearchGraphState": "autoresearch_engine.state",
    "GraphMetric": "autoresearch_engine.state",
    "create_initial_state": "autoresearch_engine.state",
    "WorkspacePreparation": "autoresearch_engine.workspace",
    "prepare_workspace": "autoresearch_engine.workspace",
    "resolve_source_repo": "autoresearch_engine.workspace",
    "LoopVirtualEnv": "autoresearch_engine.execution",
    "build_virtualenv_activation_env": "autoresearch_engine.execution",
    "build_docker_run_command": "autoresearch_engine.execution",
    "ensure_loop_venv": "autoresearch_engine.execution",
    "run_shell_command": "autoresearch_engine.execution",
}

__all__ = sorted({* _EXPORTS.keys(), "__version__"})


def __getattr__(name: str) -> Any:
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = import_module(module_name)
    value = getattr(module, name)
    globals()[name] = value
    return value
