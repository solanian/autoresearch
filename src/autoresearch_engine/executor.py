from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
from typing import Any

from autoresearch_engine.compat import (
    ResultsRow,
    best_kept_val_bpb,
    init_results_tsv,
    parse_run_log_summary_file,
    run_command_to_log,
    append_results_row,
)
from autoresearch_engine.layout import build_branch_name
from autoresearch_engine.policy import assess_simplicity
from autoresearch_engine.program_evolution import write_program_feedback

_COMPAT_DEFAULT_EDITABLE_PATHS = ("train.py",)
_COMPAT_DEFAULT_PROTECTED_PATHS = ("prepare.py", "pyproject.toml", "uv.lock", "requirements.txt")
_COMPAT_RUNTIME_IGNORES = ("results.tsv", "run.log", ".autoresearch/", "artifacts/")


def _git(repo_path: str | Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _git_ok(repo_path: str | Path, *args: str) -> bool:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_path,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def short_head(repo_path: str | Path, ref: str = "HEAD") -> str:
    return _git(repo_path, "rev-parse", "--short=7", ref)


def full_head(repo_path: str | Path, ref: str = "HEAD") -> str:
    return _git(repo_path, "rev-parse", ref)


def current_branch(repo_path: str | Path) -> str:
    return _git(repo_path, "branch", "--show-current")


def branch_exists(repo_path: str | Path, branch_name: str) -> bool:
    return _git_ok(repo_path, "rev-parse", "--verify", branch_name)


def parent_commit(repo_path: str | Path, ref: str = "HEAD") -> str | None:
    if not _git_ok(repo_path, "rev-parse", "--verify", f"{ref}^"):
        return None
    return full_head(repo_path, f"{ref}^")


def _diff_paths(repo_path: str | Path, base_ref: str, head_ref: str = "HEAD") -> list[str]:
    output = _git(repo_path, "diff", "--name-only", base_ref, head_ref)
    if not output:
        return []
    return [line.strip() for line in output.splitlines() if line.strip()]


def _is_runtime_ignored(path: str) -> bool:
    return any(path == item or path.startswith(item) for item in _COMPAT_RUNTIME_IGNORES)


def validate_compat_candidate(
    repo_path: str | Path,
    *,
    base_commit: str,
    editable_paths: tuple[str, ...] = _COMPAT_DEFAULT_EDITABLE_PATHS,
    protected_paths: tuple[str, ...] = _COMPAT_DEFAULT_PROTECTED_PATHS,
) -> str | None:
    changed_paths = [path for path in _diff_paths(repo_path, base_commit) if not _is_runtime_ignored(path)]
    if not changed_paths:
        return None
    protected_hits = [path for path in changed_paths if path in protected_paths]
    if protected_hits:
        return f"compat_violation_protected_paths:{', '.join(protected_hits)}"
    disallowed = [path for path in changed_paths if path not in editable_paths]
    if disallowed:
        return f"compat_violation_non_editable_paths:{', '.join(disallowed)}"
    return None


@dataclass(slots=True)
class CompatSetupResult:
    repo_path: str
    branch_name: str
    base_branch: str
    head_commit: str
    results_file: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CompatRunResult:
    branch_name: str
    base_commit: str | None
    candidate_commit: str
    decision: str
    status: str
    val_bpb: float | None
    memory_gb: float | None
    results_file: str
    run_log: str
    violation_reason: str | None = None
    policy_reason: str | None = None
    simplicity: dict[str, Any] | None = None
    program_feedback_file: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compat_setup(
    repo_path: str | Path,
    run_tag: str,
    *,
    base_branch: str = "master",
    results_file: str | Path = "results.tsv",
    branch_prefix: str = "autoresearch",
) -> CompatSetupResult:
    branch_name = build_branch_name(run_tag, prefix=branch_prefix)
    if branch_exists(repo_path, branch_name):
        raise RuntimeError(f"branch already exists: {branch_name}")
    _git(repo_path, "checkout", base_branch)
    _git(repo_path, "checkout", "-b", branch_name)
    results_path = Path(repo_path) / results_file
    init_results_tsv(results_path)
    return CompatSetupResult(
        repo_path=str(Path(repo_path)),
        branch_name=branch_name,
        base_branch=base_branch,
        head_commit=short_head(repo_path),
        results_file=str(results_path),
    )


def compat_run(
    repo_path: str | Path,
    *,
    description: str,
    run_command: str = "uv run train.py",
    run_log: str | Path = "run.log",
    results_file: str | Path = "results.tsv",
    timeout_sec: int = 600,
    baseline: bool = False,
) -> CompatRunResult:
    repo = Path(repo_path)
    results_path = repo / results_file
    log_path = repo / run_log
    init_results_tsv(results_path)

    candidate_commit = short_head(repo)
    baseline_commit = full_head(repo) if baseline else parent_commit(repo)
    if not baseline and baseline_commit is None:
        raise RuntimeError("compat-run requires a parent commit unless --baseline is set")

    if not baseline and baseline_commit is not None:
        violation_reason = validate_compat_candidate(repo, base_commit=baseline_commit)
        if violation_reason:
            row = ResultsRow(
                commit=candidate_commit,
                val_bpb=0.0,
                memory_gb=0.0,
                status="crash",
                description=description,
            )
            append_results_row(results_path, row)
            _git(repo, "reset", "--hard", baseline_commit)
            feedback_file = write_program_feedback(
                repo_path=repo,
                results_file=results_file,
                latest_status="crash",
                policy_reason=violation_reason,
                simplicity=None,
            )
            return CompatRunResult(
                branch_name=current_branch(repo),
                base_commit=baseline_commit,
                candidate_commit=candidate_commit,
                decision="discard",
                status="crash",
                val_bpb=None,
                memory_gb=None,
                results_file=str(results_path),
                run_log=str(log_path),
                violation_reason=violation_reason,
                policy_reason=violation_reason,
                simplicity=None,
                program_feedback_file=feedback_file,
            )

    run_status = run_command_to_log(repo, run_command, log_path, timeout_sec)
    summary = parse_run_log_summary_file(log_path)

    if baseline:
        decision = "keep"
        status = "keep"
        policy_reason = "baseline_seed"
        simplicity = None
    else:
        previous_best = best_kept_val_bpb(results_path)
        if previous_best is None:
            raise RuntimeError("compat-run requires an existing kept baseline in results.tsv")
        simplicity = assess_simplicity(repo, base_commit=baseline_commit, previous_best=previous_best, current_value=summary.val_bpb)
        if run_status == "timeout":
            decision = "discard"
            status = "timeout"
            policy_reason = "timeout"
        elif summary.crashed:
            decision = "discard"
            status = "crash"
            policy_reason = "run_crash"
        elif simplicity.keep_due_to_simplification:
            decision = "keep"
            status = "keep"
            policy_reason = simplicity.reason
        elif simplicity.reject_due_to_complexity:
            decision = "discard"
            status = "discard"
            policy_reason = simplicity.reason
        elif summary.val_bpb is not None and summary.val_bpb < previous_best:
            decision = "keep"
            status = "keep"
            policy_reason = "metric_improved"
        else:
            decision = "discard"
            status = "discard"
            policy_reason = "metric_not_improved"

    row = ResultsRow(
        commit=candidate_commit,
        val_bpb=summary.val_bpb or 0.0,
        memory_gb=summary.memory_gb or 0.0,
        status=status if status in {"keep", "discard", "crash"} else "crash",
        description=description,
    )
    append_results_row(results_path, row)

    if decision == "discard" and baseline_commit is not None:
        _git(repo, "reset", "--hard", baseline_commit)

    feedback_file = write_program_feedback(
        repo_path=repo,
        results_file=results_file,
        latest_status=status,
        policy_reason=policy_reason,
        simplicity=simplicity,
    )

    return CompatRunResult(
        branch_name=current_branch(repo),
        base_commit=baseline_commit,
        candidate_commit=candidate_commit,
        decision=decision,
        status=status,
        val_bpb=summary.val_bpb,
        memory_gb=summary.memory_gb,
        results_file=str(results_path),
        run_log=str(log_path),
        violation_reason=None,
        policy_reason=policy_reason,
        simplicity=simplicity.to_dict() if simplicity else None,
        program_feedback_file=feedback_file,
    )
