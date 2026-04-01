from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from autoresearch_engine.generic import load_project_config, normalize_project_config
from autoresearch_engine.inspection import compare_history, inspect_state, read_ledger
from autoresearch_engine.meta_policy import guard_meta_patch


@dataclass(slots=True)
class MetaPatch:
    mission_updates: dict[str, str]
    policy_updates: dict[str, Any]
    prompt_updates: dict[str, str]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def suggestion_for_pattern(pattern: str) -> str:
    return {
        "large_discard": "Recent discarded candidates were large; make mutation strategy more conservative.",
        "noop_heavy": "Recent noops suggest the search is too conservative; broaden exploration slightly.",
        "crash_heavy": "Recent crashes are elevated; favor smaller safer edits.",
        "simplification_heavy": "Near-equal results with simplification are recurring; strengthen simplicity reward.",
        "plateau": "Recent metrics are plateauing; tighten stop logic or switch mutation strategy.",
        "stable": "No strong meta adjustment required from recent history.",
    }[pattern]


@dataclass(slots=True)
class MetaInputs:
    state: dict[str, Any]
    history: dict[str, Any]
    current_config: dict[str, Any]
    current_mission: str
    recent_entries: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def collect_meta_inputs(
    *,
    state_file: str | Path,
    ledger_file: str | Path,
    project_file: str | Path,
    mission_file: str | Path,
    limit: int = 5,
) -> MetaInputs:
    history = compare_history(ledger_file, limit=limit)
    current_config = normalize_project_config(load_project_config(project_file))
    current_mission = Path(mission_file).read_text(encoding="utf-8") if Path(mission_file).exists() else "# Mission\n"
    state = inspect_state(state_file)
    return MetaInputs(
        state=state,
        history=history,
        current_config=current_config,
        current_mission=current_mission,
        recent_entries=history["recent"],
    )


def analyze_meta_inputs(inputs: MetaInputs) -> dict[str, Any]:
    recent = inputs.recent_entries
    keep_count = sum(1 for entry in recent if entry.get("last_decision") == "keep")
    discard_count = sum(1 for entry in recent if entry.get("last_decision") == "discard")
    crash_count = sum(1 for entry in recent if entry.get("last_decision") == "crash")
    noop_count = sum(1 for entry in recent if entry.get("last_decision") == "noop")
    diff_added_values = [
        ((entry.get("last_summary") or {}).get("simplicity", {}).get("diff", {}).get("added_lines"))
        for entry in recent
        if isinstance(entry.get("last_summary") or {}, dict)
    ]
    avg_added = sum(v for v in diff_added_values if isinstance(v, int)) / max(
        1, len([v for v in diff_added_values if isinstance(v, int)])
    )
    simplification_hits = sum(
        1
        for entry in recent
        if (entry.get("last_summary") or {}).get("simplicity", {}).get("keep_due_to_simplification")
    )
    plateau = (
        inputs.history["count"] >= 3
        and inputs.history["best_metric"] is not None
        and inputs.history["worst_metric"] is not None
        and abs(inputs.history["best_metric"] - inputs.history["worst_metric"]) <= 0.0005
    )

    pattern = "stable"
    if discard_count >= 2 and avg_added >= 20:
        pattern = "large_discard"
    elif noop_count >= 2:
        pattern = "noop_heavy"
    elif crash_count >= 2:
        pattern = "crash_heavy"
    elif simplification_hits >= 2:
        pattern = "simplification_heavy"
    elif plateau:
        pattern = "plateau"

    return {
        "pattern": pattern,
        "keep_count": keep_count,
        "discard_count": discard_count,
        "crash_count": crash_count,
        "noop_count": noop_count,
        "avg_added_lines": avg_added,
        "simplification_hits": simplification_hits,
        "plateau": plateau,
    }


def propose_meta_patch(analysis: dict[str, Any]) -> MetaPatch:
    pattern = analysis["pattern"]
    suggestions: list[str] = []
    mission_updates: dict[str, str] = {}
    policy_updates: dict[str, Any] = {}
    prompt_updates: dict[str, str] = {}
    reason = "recent history is stable"

    if pattern == "large_discard":
        suggestions.append("Recent discarded candidates were large; make mutation strategy more conservative.")
        mission_updates["mutation_guidance"] = "Prefer smaller optimizer and schedule changes before large architectural edits."
        mission_updates["simplicity_emphasis"] = "Stronger simplicity bias: avoid large diffs unless there is a clear hypothesis."
        prompt_updates["mutation_style"] = "favor_small_safe_edits"
        prompt_updates["simplification_bias"] = "strong"
        policy_updates["max_consecutive_noops"] = 2
        reason = "discard-heavy with large diffs"
    elif pattern == "noop_heavy":
        suggestions.append("Recent noops suggest the search is too conservative; broaden exploration slightly.")
        mission_updates["mutation_guidance"] = "Broaden exploration after repeated noops; try moderate hypothesis shifts."
        prompt_updates["mutation_style"] = "increase_exploration_width"
        policy_updates["max_consecutive_noops"] = 4
        reason = "noop-heavy recent history"
    elif pattern == "crash_heavy":
        suggestions.append("Recent crashes are elevated; favor smaller safer edits.")
        mission_updates["mutation_guidance"] = "Prefer smaller, safer edits and avoid broad architectural jumps."
        prompt_updates["crash_recovery_style"] = "safe_recovery_first"
        policy_updates["retry_on_crash"] = 1
        policy_updates["soft_max_edit_lines"] = 10
        reason = "crash-heavy recent history"
    elif pattern == "simplification_heavy":
        suggestions.append("Near-equal results with simplification are recurring; strengthen simplicity reward.")
        mission_updates["simplicity_emphasis"] = "Reward simplification strongly when results remain near baseline."
        prompt_updates["simplification_bias"] = "strong"
        reason = "repeated simplification wins"
    elif pattern == "plateau":
        suggestions.append("Recent metrics are plateauing; tighten stop logic or switch mutation strategy.")
        mission_updates["mutation_guidance"] = "Switch mutation strategy when the search plateaus."
        prompt_updates["mutation_style"] = "switch_strategy_on_plateau"
        policy_updates["plateau_margin"] = 0.0005
        reason = "plateau recent history"
    else:
        suggestions.append("No strong meta adjustment required from recent history.")

    patch = MetaPatch(
        mission_updates=mission_updates,
        policy_updates=policy_updates,
        prompt_updates=prompt_updates,
        reason=reason,
    )
    return patch


def build_meta_feedback(ledger_file: str | Path, *, limit: int = 5) -> dict[str, Any]:
    history = compare_history(ledger_file, limit=limit)
    analysis = analyze_meta_inputs(
        MetaInputs(
            state={},
            history=history,
            current_config={},
            current_mission="",
            recent_entries=history["recent"],
        )
    )
    patch = propose_meta_patch(analysis)
    return {
        "history": history,
        "analysis": analysis,
        "suggestions": [suggestion_for_pattern(analysis["pattern"])],
        "patch": patch.to_dict(),
    }


def build_meta_feedback_from_parts(inputs: MetaInputs, analysis: dict[str, Any], patch: MetaPatch) -> dict[str, Any]:
    return {
        "history": inputs.history,
        "analysis": analysis,
        "suggestions": [suggestion_for_pattern(analysis["pattern"])],
        "patch": patch.to_dict(),
    }


def render_meta_feedback_text(feedback: dict[str, Any]) -> str:
    history = feedback["history"]
    patch = feedback["patch"]
    lines = [
        "# Meta Feedback",
        "",
        f"Recent records considered: {history['count']}",
        f"Best metric: {history['best_metric']}",
        f"Worst metric: {history['worst_metric']}",
        "",
        "Suggestions:",
    ]
    lines.extend(f"- {item}" for item in feedback["suggestions"])
    lines.extend(
        [
            "",
            "Proposed patch:",
            f"- reason: {patch['reason']}",
            f"- mission_updates: {json.dumps(patch['mission_updates'], ensure_ascii=False)}",
            f"- policy_updates: {json.dumps(patch['policy_updates'], ensure_ascii=False)}",
            f"- prompt_updates: {json.dumps(patch['prompt_updates'], ensure_ascii=False)}",
        ]
    )
    return "\n".join(lines) + "\n"


def apply_meta_patch(
    *,
    repo_path: str | Path,
    feedback: dict[str, Any],
    project_file: str | Path = "project.yaml",
    mission_file: str | Path = "mission.md",
) -> dict[str, str]:
    repo = Path(repo_path)
    project_path = repo / project_file
    mission_path = repo / mission_file
    guarded = guard_meta_patch(normalize_project_config(load_project_config(project_path)), feedback["patch"])
    patch = guarded.to_dict()

    backup_dir = repo / ".autoresearch" / "meta-backups" / Path(project_path).stem
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_index = len(list(backup_dir.glob("*.yaml"))) + 1
    (backup_dir / f"project-{backup_index:04d}.yaml").write_text(project_path.read_text(encoding="utf-8"), encoding="utf-8")
    if mission_path.exists():
        mission_backup_dir = repo / ".autoresearch" / "meta-backups" / Path(mission_path).stem
        mission_backup_dir.mkdir(parents=True, exist_ok=True)
        backup_index_md = len(list(mission_backup_dir.glob("*.md"))) + 1
        (mission_backup_dir / f"mission-{backup_index_md:04d}.md").write_text(mission_path.read_text(encoding="utf-8"), encoding="utf-8")

    config = normalize_project_config(load_project_config(project_path))
    config["policy"].update(patch["policy_updates"])
    if patch["prompt_updates"]:
        config.setdefault("meta", {})
        config["meta"].setdefault("prompt_updates", {})
        config["meta"]["prompt_updates"].update(patch["prompt_updates"])
    project_path.write_text(
        __import__("yaml").safe_dump(config, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    mission_text = mission_path.read_text(encoding="utf-8") if mission_path.exists() else "# Mission\n\n"
    if patch["mission_updates"]:
        mission_text = mission_text.rstrip() + "\n\nMeta Guidance\n"
        for key, value in patch["mission_updates"].items():
            mission_text += f"- {key}: {value}\n"
    mission_path.write_text(mission_text.rstrip() + "\n", encoding="utf-8")

    feedback_path = repo / "meta_feedback.md"
    feedback_path.write_text(render_meta_feedback_text(feedback), encoding="utf-8")
    patch_path = repo / "meta_patch.json"
    patch_path.write_text(json.dumps(patch, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    history_path = repo / "meta_history.jsonl"
    with history_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"feedback": feedback, "guarded_patch": patch}, sort_keys=True) + "\n")
    return {
        "project_config_path": str(project_path),
        "mission_path": str(mission_path),
        "meta_feedback_path": str(feedback_path),
        "meta_patch_path": str(patch_path),
        "meta_history_path": str(history_path),
    }
