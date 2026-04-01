from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from typing import Any


ALLOWED_POLICY_KEYS = {
    "max_consecutive_noops",
    "max_consecutive_failures",
    "retry_on_crash",
    "plateau_margin",
    "soft_max_edit_lines",
}
ALLOWED_PROMPT_KEYS = {
    "mutation_style",
    "crash_recovery_style",
    "simplification_bias",
}
MAX_POLICY_UPDATES = 2


@dataclass(slots=True)
class GuardedMetaPatch:
    mission_updates: dict[str, str]
    policy_updates: dict[str, Any]
    prompt_updates: dict[str, str]
    reason: str
    dropped_fields: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clamp_int(value: Any, current: int, *, max_delta: int = 1, minimum: int = 0) -> int:
    target = int(value)
    lowered = max(current - max_delta, target)
    raised = min(current + max_delta, lowered)
    return max(minimum, raised)


def _clamp_float(value: Any, current: float, *, max_delta: float, minimum: float) -> float:
    target = float(value)
    target = max(current - max_delta, target)
    target = min(current + max_delta, target)
    return max(minimum, target)


def guard_meta_patch(current_config: dict[str, Any], patch: dict[str, Any]) -> GuardedMetaPatch:
    config = deepcopy(current_config)
    current_policy = config.get("policy", {})
    proposed_policy = patch.get("policy_updates", {})
    proposed_prompt = patch.get("prompt_updates", {})
    dropped: list[str] = []

    filtered_policy: dict[str, Any] = {}
    for key, value in proposed_policy.items():
        if key not in ALLOWED_POLICY_KEYS:
            dropped.append(f"policy:{key}")
            continue
        if len(filtered_policy) >= MAX_POLICY_UPDATES:
            dropped.append(f"policy_limit:{key}")
            continue
        if key in {"max_consecutive_noops", "max_consecutive_failures", "retry_on_crash"}:
            current_value = int(current_policy.get(key, value))
            filtered_policy[key] = _clamp_int(value, current_value, max_delta=1, minimum=0)
        elif key == "plateau_margin":
            current_value = float(current_policy.get(key, value))
            filtered_policy[key] = _clamp_float(value, current_value, max_delta=0.001, minimum=0.0001)
        elif key == "soft_max_edit_lines":
            current_value = int(current_policy.get(key, value))
            filtered_policy[key] = _clamp_int(value, current_value, max_delta=10, minimum=1)

    filtered_prompt: dict[str, str] = {}
    for key, value in proposed_prompt.items():
        if key not in ALLOWED_PROMPT_KEYS:
            dropped.append(f"prompt:{key}")
            continue
        filtered_prompt[key] = str(value)

    mission_updates = {str(key): str(value) for key, value in patch.get("mission_updates", {}).items()}
    return GuardedMetaPatch(
        mission_updates=mission_updates,
        policy_updates=filtered_policy,
        prompt_updates=filtered_prompt,
        reason=str(patch.get("reason", "")),
        dropped_fields=dropped,
    )
