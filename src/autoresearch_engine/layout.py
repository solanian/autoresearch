from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Any


_NON_SLUG = re.compile(r"[^a-z0-9]+")
_NON_TAG = re.compile(r"[^a-z0-9-]+")


def normalize_name(value: str) -> str:
    slug = _NON_SLUG.sub("-", value.strip().lower()).strip("-")
    return slug or "project"


def build_branch_name(run_tag: str, prefix: str = "autoresearch") -> str:
    normalized_tag = _NON_TAG.sub("", run_tag.strip().lower())
    normalized_tag = normalized_tag or "run"
    return f"{prefix}/{normalized_tag}"


@dataclass(slots=True)
class RunLayout:
    project_name: str
    run_id: str
    run_dir: str
    workspace_dir: str
    artifacts_dir: str
    ledger_file: str
    state_file: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_run_layout(root: str | Path, project_name: str, run_id: str) -> RunLayout:
    root_path = Path(root)
    project_slug = normalize_name(project_name)
    run_dir = root_path / project_slug / run_id
    return RunLayout(
        project_name=project_slug,
        run_id=run_id,
        run_dir=str(run_dir),
        workspace_dir=str(run_dir / "workspace"),
        artifacts_dir=str(run_dir / "artifacts"),
        ledger_file=str(run_dir / "ledger.jsonl"),
        state_file=str(run_dir / "state.json"),
    )
