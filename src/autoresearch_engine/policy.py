from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
from typing import Any


@dataclass(slots=True)
class DiffStats:
    added_lines: int
    deleted_lines: int
    net_lines: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SimplicityAssessment:
    diff: DiffStats
    keep_due_to_simplification: bool
    reject_due_to_complexity: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PolicyDecision:
    stop_reason: str | None = None
    require_human_approval: bool = False
    retry_allowed: bool = False
    retry_delay_seconds: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def diff_stats(repo_path: str | Path, base_commit: str, head_ref: str = "HEAD") -> DiffStats:
    result = subprocess.run(
        ["git", "diff", "--numstat", base_commit, head_ref],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    added = 0
    deleted = 0
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        add_raw, del_raw, _path = parts[:3]
        if add_raw.isdigit():
            added += int(add_raw)
        if del_raw.isdigit():
            deleted += int(del_raw)
    return DiffStats(added_lines=added, deleted_lines=deleted, net_lines=added - deleted)


def assess_simplicity(
    repo_path: str | Path,
    *,
    base_commit: str,
    previous_best: float,
    current_value: float | None,
    min_meaningful_improvement: float = 0.001,
    equal_margin: float = 0.0005,
    large_expansion_lines: int = 20,
    simplification_deleted_lines: int = 5,
) -> SimplicityAssessment:
    stats = diff_stats(repo_path, base_commit)
    if current_value is None:
        return SimplicityAssessment(stats, False, False, "no_metric")

    improvement = previous_best - current_value
    simplified = stats.deleted_lines >= simplification_deleted_lines and stats.net_lines <= 0
    if current_value <= previous_best + equal_margin and simplified:
        return SimplicityAssessment(stats, True, False, "near_equal_but_simpler")
    if improvement > 0 and improvement < min_meaningful_improvement and stats.added_lines >= large_expansion_lines:
        return SimplicityAssessment(stats, False, True, "small_gain_too_complex")
    return SimplicityAssessment(stats, False, False, "neutral")


def evaluate_runtime_policy(
    *,
    last_decision: str | None,
    consecutive_crashes: int,
    consecutive_noops: int,
    iteration: int,
    max_iterations: int,
    last_metric: float | None,
    best_metric: float | None,
    plateau_margin: float = 0.0005,
    enable_human_approval: bool = False,
    require_approval_delta: float = 0.01,
) -> PolicyDecision:
    if last_decision == "crash" and consecutive_crashes >= 3:
        return PolicyDecision(stop_reason="crash_limit_reached")
    if last_decision == "noop" and consecutive_noops >= 3:
        return PolicyDecision(stop_reason="noop_limit_reached")
    if iteration >= max_iterations:
        return PolicyDecision(stop_reason="max_iterations_reached")
    if last_metric is not None and best_metric is not None:
        if abs(best_metric - last_metric) <= plateau_margin and iteration > 0:
            return PolicyDecision(stop_reason="plateau_reached")
        improvement = best_metric - last_metric
        if enable_human_approval and improvement > require_approval_delta:
            return PolicyDecision(require_human_approval=True)
    return PolicyDecision()
