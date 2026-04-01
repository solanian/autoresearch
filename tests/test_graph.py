from __future__ import annotations

from autoresearch_engine.adapters import CompatAdapter, GenericAdapter, get_adapter
from autoresearch_engine.graph import build_execution_graph_spec, build_intake_graph_spec
from autoresearch_engine.state import create_initial_state


def test_create_initial_state_defaults_to_intake_phase() -> None:
    state = create_initial_state(mode="compat", repo_path="/tmp/repo")

    assert state.mode == "compat"
    assert state.phase == "intake"
    assert state.repo_path == "/tmp/repo"


def test_get_adapter_returns_expected_adapter_types() -> None:
    assert isinstance(get_adapter("compat"), CompatAdapter)
    assert isinstance(get_adapter("generic"), GenericAdapter)


def test_build_intake_graph_spec_contains_expected_nodes() -> None:
    graph = build_intake_graph_spec()

    node_names = [node.name for node in graph.nodes]
    assert graph.name == "intake"
    assert graph.start_node == "load_existing_config"
    assert "build_project_config" in node_names
    assert "validate_intake" in node_names


def test_build_execution_graph_spec_contains_expected_nodes() -> None:
    graph = build_execution_graph_spec()

    node_names = [node.name for node in graph.nodes]
    assert graph.name == "execution"
    assert graph.start_node == "setup"
    assert "baseline" in node_names
    assert "record" in node_names
    assert any(edge.source == "stop_check" and edge.target == "mutate" for edge in graph.edges)
