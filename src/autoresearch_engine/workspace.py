from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
from typing import Any

from autoresearch_engine.layout import build_branch_name


def _git(repo_path: str | Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


@dataclass(slots=True)
class WorkspacePreparation:
    source_repo: str
    workspace_path: str
    checkout_strategy: str
    branch_name: str | None
    source_branch: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_source_repo(config: dict[str, Any], fallback_repo_path: str | Path) -> str:
    source = config.get("source", {})
    source_type = source.get("type", "local")
    if source_type == "local":
        local_path = source.get("local_path") or str(fallback_repo_path)
        return str(Path(local_path).resolve())
    return str(Path(fallback_repo_path).resolve())


def prepare_workspace(
    *,
    source_repo: str | Path,
    run_root: str | Path,
    project_name: str,
    run_id: str,
    checkout_strategy: str,
    default_branch: str = "main",
    branch_prefix: str = "autoresearch",
) -> WorkspacePreparation:
    source_repo_path = Path(source_repo).resolve()
    run_root_path = Path(run_root).resolve()
    run_root_path.mkdir(parents=True, exist_ok=True)

    if checkout_strategy == "inplace":
        return WorkspacePreparation(
            source_repo=str(source_repo_path),
            workspace_path=str(source_repo_path),
            checkout_strategy=checkout_strategy,
            branch_name=None,
            source_branch=_git(source_repo_path, "branch", "--show-current"),
        )

    workspace_path = run_root_path / project_name / run_id / "workspace"
    if workspace_path.exists():
        subprocess.run(["rm", "-rf", str(workspace_path)], check=True)
    workspace_path.parent.mkdir(parents=True, exist_ok=True)

    if checkout_strategy == "clone":
        subprocess.run(["git", "clone", str(source_repo_path), str(workspace_path)], check=True, capture_output=True, text=True)
        _git(workspace_path, "checkout", default_branch)
        return WorkspacePreparation(
            source_repo=str(source_repo_path),
            workspace_path=str(workspace_path),
            checkout_strategy=checkout_strategy,
            branch_name=None,
            source_branch=default_branch,
        )

    if checkout_strategy == "worktree":
        branch_name = build_branch_name(run_id, prefix=branch_prefix)
        subprocess.run(
            ["git", "worktree", "add", "-b", branch_name, str(workspace_path), default_branch],
            cwd=source_repo_path,
            check=True,
            capture_output=True,
            text=True,
        )
        return WorkspacePreparation(
            source_repo=str(source_repo_path),
            workspace_path=str(workspace_path),
            checkout_strategy=checkout_strategy,
            branch_name=branch_name,
            source_branch=default_branch,
        )

    raise ValueError(f"unsupported checkout_strategy: {checkout_strategy}")
