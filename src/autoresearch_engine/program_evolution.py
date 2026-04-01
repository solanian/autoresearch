from __future__ import annotations

from pathlib import Path

from autoresearch_engine.compat import ResultsRow, read_results_rows
from autoresearch_engine.policy import SimplicityAssessment


def build_program_feedback_text(
    *,
    program_path: str | Path,
    results_rows: list[ResultsRow],
    latest_status: str,
    policy_reason: str | None,
    simplicity: SimplicityAssessment | None,
) -> str:
    recent = results_rows[-5:]
    keep_count = sum(1 for row in recent if row.status == "keep")
    discard_count = sum(1 for row in recent if row.status == "discard")
    crash_count = sum(1 for row in recent if row.status == "crash")
    lines = [
        "# Program Feedback",
        "",
        f"Source prompt: `{program_path}`",
        f"Recent rows considered: {len(recent)}",
        f"Recent keep/discard/crash: {keep_count}/{discard_count}/{crash_count}",
        f"Latest status: {latest_status}",
    ]
    if policy_reason:
        lines.append(f"Latest policy reason: {policy_reason}")
    if simplicity:
        lines.extend(
            [
                "",
                "Simplicity assessment:",
                f"- added_lines: {simplicity.diff.added_lines}",
                f"- deleted_lines: {simplicity.diff.deleted_lines}",
                f"- net_lines: {simplicity.diff.net_lines}",
                f"- reason: {simplicity.reason}",
            ]
        )
    lines.append("")
    lines.append("Suggested prompt adjustments:")
    if crash_count >= 2:
        lines.append("- Emphasize smaller, safer edits and faster crash recovery.")
    if discard_count > keep_count:
        lines.append("- Encourage stronger prior filtering before large code changes.")
    if simplicity and simplicity.reject_due_to_complexity:
        lines.append("- Strengthen the simplicity criterion; small gains do not justify large expansions.")
    if simplicity and simplicity.keep_due_to_simplification:
        lines.append("- Explicitly reward near-equal results when the code becomes simpler.")
    if policy_reason and policy_reason.startswith("compat_violation"):
        lines.append("- Re-emphasize that only `train.py` is editable in compat mode.")
    if len(lines) == 8:
        lines.append("- No urgent prompt adjustment detected from recent results.")
    return "\n".join(lines) + "\n"


def write_program_feedback(
    *,
    repo_path: str | Path,
    results_file: str | Path,
    program_file: str | Path = "program.md",
    latest_status: str,
    policy_reason: str | None,
    simplicity: SimplicityAssessment | None,
) -> str:
    repo = Path(repo_path)
    rows = read_results_rows(repo / results_file)
    feedback_path = repo / "program.feedback.md"
    feedback_path.write_text(
        build_program_feedback_text(
            program_path=repo / program_file,
            results_rows=rows,
            latest_status=latest_status,
            policy_reason=policy_reason,
            simplicity=simplicity,
        ),
        encoding="utf-8",
    )
    return str(feedback_path)
