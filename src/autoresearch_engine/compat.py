from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
import subprocess
from typing import Any


_SUMMARY_RE = re.compile(r"^(?P<key>[A-Za-z_]+):\s+(?P<value>.+)$")
_RESULTS_HEADER = "commit\tval_bpb\tmemory_gb\tstatus\tdescription\n"


@dataclass(slots=True)
class RunLogSummary:
    val_bpb: float | None = None
    training_seconds: float | None = None
    total_seconds: float | None = None
    peak_vram_mb: float | None = None
    mfu_percent: float | None = None
    total_tokens_M: float | None = None
    num_steps: int | None = None
    num_params_M: float | None = None
    depth: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def memory_gb(self) -> float | None:
        if self.peak_vram_mb is None:
            return None
        return round(self.peak_vram_mb / 1024.0, 1)

    @property
    def crashed(self) -> bool:
        return self.val_bpb is None


@dataclass(slots=True)
class ResultsRow:
    commit: str
    val_bpb: float
    memory_gb: float
    status: str
    description: str

    def to_tsv(self) -> str:
        description = self.description.replace("\t", " ").replace("\n", " ").strip()
        return (
            f"{self.commit}\t{self.val_bpb:.6f}\t{self.memory_gb:.1f}\t"
            f"{self.status}\t{description}\n"
        )


def _parse_value(key: str, raw: str) -> float | int | None:
    stripped = raw.strip()
    if not stripped:
        return None
    if key in {"num_steps", "depth"}:
        return int(float(stripped))
    return float(stripped)


def parse_run_log_summary_text(text: str) -> RunLogSummary:
    values: dict[str, Any] = {}
    for line in text.splitlines():
        match = _SUMMARY_RE.match(line.strip())
        if not match:
            continue
        key = match.group("key")
        if key not in RunLogSummary.__dataclass_fields__:
            continue
        values[key] = _parse_value(key, match.group("value"))
    return RunLogSummary(**values)


def parse_run_log_summary_file(path: str | Path) -> RunLogSummary:
    return parse_run_log_summary_text(Path(path).read_text(encoding="utf-8"))


def init_results_tsv(path: str | Path) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        return
    output.write_text(_RESULTS_HEADER, encoding="utf-8")


def append_results_row(path: str | Path, row: ResultsRow) -> None:
    output = Path(path)
    if not output.exists():
        init_results_tsv(output)
    with output.open("a", encoding="utf-8") as handle:
        handle.write(row.to_tsv())


def read_results_rows(path: str | Path) -> list[ResultsRow]:
    input_path = Path(path)
    if not input_path.exists():
        return []
    rows: list[ResultsRow] = []
    lines = input_path.read_text(encoding="utf-8").splitlines()
    for line in lines[1:]:
        if not line.strip():
            continue
        commit, val_bpb, memory_gb, status, description = line.split("\t", 4)
        rows.append(
            ResultsRow(
                commit=commit,
                val_bpb=float(val_bpb),
                memory_gb=float(memory_gb),
                status=status,
                description=description,
            )
        )
    return rows


def best_kept_val_bpb(path: str | Path) -> float | None:
    kept_rows = [row.val_bpb for row in read_results_rows(path) if row.status == "keep"]
    if not kept_rows:
        return None
    return min(kept_rows)


def run_command_to_log(
    repo_path: str | Path,
    command: str,
    log_file: str | Path,
    timeout_sec: int,
) -> str:
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as handle:
        try:
            completed = subprocess.run(
                command,
                cwd=repo_path,
                shell=True,
                stdout=handle,
                stderr=subprocess.STDOUT,
                timeout=timeout_sec,
                check=False,
                text=True,
            )
        except subprocess.TimeoutExpired:
            return "timeout"
    return "ok" if completed.returncode == 0 else "error"
