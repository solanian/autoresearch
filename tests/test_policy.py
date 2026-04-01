from __future__ import annotations

from autoresearch_engine.policy import evaluate_runtime_policy


def test_evaluate_runtime_policy_triggers_plateau_stop() -> None:
    decision = evaluate_runtime_policy(
        last_decision="discard",
        consecutive_crashes=0,
        consecutive_noops=0,
        iteration=2,
        max_iterations=10,
        last_metric=1.0,
        best_metric=1.0003,
        plateau_margin=0.001,
    )

    assert decision.stop_reason == "plateau_reached"


def test_evaluate_runtime_policy_requires_approval_for_large_gain() -> None:
    decision = evaluate_runtime_policy(
        last_decision="keep",
        consecutive_crashes=0,
        consecutive_noops=0,
        iteration=1,
        max_iterations=10,
        last_metric=0.9,
        best_metric=1.0,
        enable_human_approval=True,
        require_approval_delta=0.05,
    )

    assert decision.require_human_approval


def test_evaluate_runtime_policy_does_not_require_approval_by_default() -> None:
    decision = evaluate_runtime_policy(
        last_decision="keep",
        consecutive_crashes=0,
        consecutive_noops=0,
        iteration=1,
        max_iterations=10,
        last_metric=0.9,
        best_metric=1.0,
        require_approval_delta=0.05,
    )

    assert not decision.require_human_approval
