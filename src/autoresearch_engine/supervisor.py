from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from autoresearch_engine.graph import compile_execution_graph, compile_meta_graph
from autoresearch_engine.persistence import append_ledger_entry, ensure_state_paths, load_state, save_state
from autoresearch_engine.runtime import execution_lock, signal_safe_state_flush
from autoresearch_engine.state import AutoresearchGraphState, create_initial_state, state_from_dict


@dataclass(slots=True)
class SupervisorResult:
    status: str
    state_file: str
    stop_reason: str | None
    iteration: int
    last_decision: str | None
    errors: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

def run_execution_supervisor(
    *,
    initial_state: AutoresearchGraphState | None = None,
    state_file: str | Path | None = None,
) -> SupervisorResult:
    if state_file is not None:
        state = load_state(state_file)
    elif initial_state is not None:
        state = initial_state
    else:
        raise ValueError("either initial_state or state_file is required")

    ensure_state_paths(state)
    save_state(state)
    graph = compile_execution_graph()
    try:
        with execution_lock(state), signal_safe_state_flush(state):
            append_ledger_entry(state, "supervisor_start")
            result = graph.invoke(state.to_dict())
            state = state_from_dict(result)
            if state.mode == "generic" and bool(state.user_answers.get("enable_meta_loop", True)):
                meta_every = int(state.user_answers.get("meta_every_n_iterations", 5))
                if state.iteration > 0 and (state.iteration % meta_every == 0 or state.stop_reason is not None):
                    meta_graph = compile_meta_graph()
                    state = state_from_dict(meta_graph.invoke(state.to_dict()))
            ensure_state_paths(state)
            save_state(state)
            append_ledger_entry(state, "supervisor_complete")
            return SupervisorResult(
                status="completed" if not state.stop_reason else "stopped",
                state_file=state.state_file,
                stop_reason=state.stop_reason,
                iteration=state.iteration,
                last_decision=state.last_decision,
                errors=state.errors,
            )
    except KeyboardInterrupt:
        state.phase = "supervisor_interrupt"
        ensure_state_paths(state)
        save_state(state)
        append_ledger_entry(state, "supervisor_interrupt")
        return SupervisorResult(
            status="interrupted",
            state_file=state.state_file,
            stop_reason=state.stop_reason,
            iteration=state.iteration,
            last_decision=state.last_decision,
            errors=state.errors,
        )
    except Exception as error:
        state.phase = "supervisor_error"
        state.errors.append(str(error))
        state.stop_reason = "supervisor_error"
        ensure_state_paths(state)
        save_state(state)
        append_ledger_entry(state, "supervisor_error")
        return SupervisorResult(
            status="failed",
            state_file=state.state_file,
            stop_reason=state.stop_reason,
            iteration=state.iteration,
            last_decision=state.last_decision,
            errors=state.errors,
        )


def create_supervisor_state(
    *,
    repo_path: str,
    mode: str,
    run_tag: str,
    phase: str = "setup",
    max_iterations: int = 1,
    user_answers: dict[str, Any] | None = None,
) -> AutoresearchGraphState:
    state = create_initial_state(mode=mode, phase=phase, repo_path=repo_path)
    state.run_tag = run_tag
    state.max_iterations = max_iterations
    if user_answers:
        state.user_answers.update(user_answers)
    return state
