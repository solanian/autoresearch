from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from autoresearch_engine.nodes.decision import apply_node, decide_node, record_node, stop_check_node
from autoresearch_engine.nodes.experiment import commit_node, mutate_node, parse_node, run_node
from autoresearch_engine.nodes.intake import (
    ask_user_node,
    build_mission_node,
    build_program_compat_node,
    build_project_config_node,
    detect_missing_fields_node,
    load_existing_config_node,
    normalize_answers_node,
    validate_intake_node,
)
from autoresearch_engine.nodes.meta import meta_analyze_node, meta_apply_node, meta_collect_node, meta_propose_node, meta_record_node
from autoresearch_engine.nodes.setup import baseline_node, setup_node
from autoresearch_engine.persistence import ensure_state_paths, save_state
from autoresearch_engine.state import AutoresearchGraphState, state_from_dict


@dataclass(slots=True)
class NodeSpec:
    name: str
    callable_path: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class EdgeSpec:
    source: str
    target: str
    condition: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class GraphSpec:
    name: str
    start_node: str
    end_nodes: list[str]
    nodes: list[NodeSpec]
    edges: list[EdgeSpec]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "start_node": self.start_node,
            "end_nodes": self.end_nodes,
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
        }


def build_intake_graph_spec() -> GraphSpec:
    nodes = [
        NodeSpec("load_existing_config", f"{load_existing_config_node.__module__}.{load_existing_config_node.__name__}"),
        NodeSpec("detect_missing_fields", f"{detect_missing_fields_node.__module__}.{detect_missing_fields_node.__name__}"),
        NodeSpec("ask_user", f"{ask_user_node.__module__}.{ask_user_node.__name__}"),
        NodeSpec("normalize_answers", f"{normalize_answers_node.__module__}.{normalize_answers_node.__name__}"),
        NodeSpec("build_project_config", f"{build_project_config_node.__module__}.{build_project_config_node.__name__}"),
        NodeSpec("build_mission", f"{build_mission_node.__module__}.{build_mission_node.__name__}"),
        NodeSpec("build_program_compat", f"{build_program_compat_node.__module__}.{build_program_compat_node.__name__}"),
        NodeSpec("validate_intake", f"{validate_intake_node.__module__}.{validate_intake_node.__name__}"),
    ]
    edges = [
        EdgeSpec("load_existing_config", "detect_missing_fields"),
        EdgeSpec("detect_missing_fields", "ask_user", "missing_fields_present"),
        EdgeSpec("detect_missing_fields", "normalize_answers", "missing_fields_empty"),
        EdgeSpec("ask_user", "normalize_answers"),
        EdgeSpec("normalize_answers", "build_project_config"),
        EdgeSpec("build_project_config", "build_mission"),
        EdgeSpec("build_mission", "build_program_compat"),
        EdgeSpec("build_program_compat", "validate_intake"),
    ]
    return GraphSpec("intake", "load_existing_config", ["validate_intake"], nodes, edges)


def build_execution_graph_spec() -> GraphSpec:
    nodes = [
        NodeSpec("setup", f"{setup_node.__module__}.{setup_node.__name__}"),
        NodeSpec("baseline", f"{baseline_node.__module__}.{baseline_node.__name__}"),
        NodeSpec("mutate", f"{mutate_node.__module__}.{mutate_node.__name__}"),
        NodeSpec("commit", f"{commit_node.__module__}.{commit_node.__name__}"),
        NodeSpec("run", f"{run_node.__module__}.{run_node.__name__}"),
        NodeSpec("parse", f"{parse_node.__module__}.{parse_node.__name__}"),
        NodeSpec("decide", f"{decide_node.__module__}.{decide_node.__name__}"),
        NodeSpec("apply", f"{apply_node.__module__}.{apply_node.__name__}"),
        NodeSpec("record", f"{record_node.__module__}.{record_node.__name__}"),
        NodeSpec("stop_check", f"{stop_check_node.__module__}.{stop_check_node.__name__}"),
    ]
    edges = [
        EdgeSpec("setup", "baseline"),
        EdgeSpec("baseline", "mutate"),
        EdgeSpec("mutate", "commit"),
        EdgeSpec("commit", "run", "candidate_commit_present"),
        EdgeSpec("run", "parse"),
        EdgeSpec("parse", "decide", "metric_present"),
        EdgeSpec("decide", "apply"),
        EdgeSpec("apply", "record"),
        EdgeSpec("record", "stop_check"),
        EdgeSpec("stop_check", "mutate", "continue"),
    ]
    return GraphSpec("execution", "setup", ["stop_check"], nodes, edges)


class GraphStateDict(TypedDict, total=False):
    mode: str
    phase: str
    next_node: str
    repo_path: str
    run_root: str
    run_tag: str
    branch_name: str
    iteration: int
    baseline_commit: str | None
    last_kept_commit: str | None
    candidate_commit: str | None
    max_iterations: int
    results_file: str
    ledger_file: str
    state_file: str
    run_log: str
    result_file: str
    primary_metric: dict[str, Any]
    last_summary: dict[str, Any] | None
    last_decision: str | None
    consecutive_crashes: int
    consecutive_noops: int
    stop_reason: str | None
    project_config: dict[str, Any] | None
    mission_text: str | None
    program_text: str | None
    missing_fields: list[str]
    user_answers: dict[str, Any]
    artifacts: dict[str, str]
    errors: list[str]
    adapter_payload: dict[str, Any]
    meta_payload: dict[str, Any]


def _state_from_dict(state: GraphStateDict) -> AutoresearchGraphState:
    return state_from_dict(dict(state))


def _update_from_node(fn):
    def wrapper(state: GraphStateDict) -> GraphStateDict:
        next_state = fn(_state_from_dict(state))
        if next_state.phase != "intake":
            ensure_state_paths(next_state)
            save_state(next_state)
        return next_state.to_dict()

    return wrapper


def _route_from_next_node(state: GraphStateDict) -> str:
    return state.get("next_node", "setup")


def _route_after_missing_fields(state: GraphStateDict) -> str:
    return "ask_user" if state.get("missing_fields") else "normalize_answers"


def _route_after_commit(state: GraphStateDict) -> str:
    return "run" if state.get("candidate_commit") else "stop_check"


def _route_after_stop_check(state: GraphStateDict) -> str:
    if state.get("stop_reason"):
        return END
    if int(state.get("iteration", 0)) >= int(state.get("max_iterations", 1)):
        return END
    return "mutate"


def compile_intake_graph():
    builder = StateGraph(GraphStateDict)
    builder.add_node("load_existing_config", _update_from_node(load_existing_config_node))
    builder.add_node("detect_missing_fields", _update_from_node(detect_missing_fields_node))
    builder.add_node("ask_user", _update_from_node(ask_user_node))
    builder.add_node("normalize_answers", _update_from_node(normalize_answers_node))
    builder.add_node("build_project_config", _update_from_node(build_project_config_node))
    builder.add_node("build_mission", _update_from_node(build_mission_node))
    builder.add_node("build_program_compat", _update_from_node(build_program_compat_node))
    builder.add_node("validate_intake", _update_from_node(validate_intake_node))

    builder.add_edge(START, "load_existing_config")
    builder.add_edge("load_existing_config", "detect_missing_fields")
    builder.add_conditional_edges(
        "detect_missing_fields",
        _route_after_missing_fields,
        {
            "ask_user": "ask_user",
            "normalize_answers": "normalize_answers",
        },
    )
    builder.add_edge("ask_user", "normalize_answers")
    builder.add_edge("normalize_answers", "build_project_config")
    builder.add_edge("build_project_config", "build_mission")
    builder.add_edge("build_mission", "build_program_compat")
    builder.add_edge("build_program_compat", "validate_intake")
    builder.add_edge("validate_intake", END)
    return builder.compile(checkpointer=False)


def compile_execution_graph():
    builder = StateGraph(GraphStateDict)
    builder.add_node("dispatch", lambda state: state)
    builder.add_node("setup", _update_from_node(setup_node))
    builder.add_node("baseline", _update_from_node(baseline_node))
    builder.add_node("mutate", _update_from_node(mutate_node))
    builder.add_node("commit", _update_from_node(commit_node))
    builder.add_node("run", _update_from_node(run_node))
    builder.add_node("parse", _update_from_node(parse_node))
    builder.add_node("decide", _update_from_node(decide_node))
    builder.add_node("apply", _update_from_node(apply_node))
    builder.add_node("record", _update_from_node(record_node))
    builder.add_node("stop_check", _update_from_node(stop_check_node))

    builder.add_edge(START, "dispatch")
    builder.add_conditional_edges(
        "dispatch",
        _route_from_next_node,
        {
            "setup": "setup",
            "baseline": "baseline",
            "mutate": "mutate",
            "commit": "commit",
            "run": "run",
            "parse": "parse",
            "decide": "decide",
            "apply": "apply",
            "record": "record",
            "stop_check": "stop_check",
        },
    )
    builder.add_edge("setup", "baseline")
    builder.add_edge("baseline", "mutate")
    builder.add_edge("mutate", "commit")
    builder.add_conditional_edges(
        "commit",
        _route_after_commit,
        {
            "run": "run",
            "stop_check": "stop_check",
        },
    )
    builder.add_edge("run", "parse")
    builder.add_edge("parse", "decide")
    builder.add_edge("decide", "apply")
    builder.add_edge("apply", "record")
    builder.add_edge("record", "stop_check")
    builder.add_conditional_edges("stop_check", _route_after_stop_check, {"mutate": "mutate", END: END})
    return builder.compile(checkpointer=False)


def compile_meta_graph():
    builder = StateGraph(GraphStateDict)
    builder.add_node("meta_collect", _update_from_node(meta_collect_node))
    builder.add_node("meta_analyze", _update_from_node(meta_analyze_node))
    builder.add_node("meta_propose", _update_from_node(meta_propose_node))
    builder.add_node("meta_apply", _update_from_node(meta_apply_node))
    builder.add_node("meta_record", _update_from_node(meta_record_node))

    builder.add_edge(START, "meta_collect")
    builder.add_edge("meta_collect", "meta_analyze")
    builder.add_edge("meta_analyze", "meta_propose")
    builder.add_edge("meta_propose", "meta_apply")
    builder.add_edge("meta_apply", "meta_record")
    builder.add_edge("meta_record", END)
    return builder.compile(checkpointer=False)
