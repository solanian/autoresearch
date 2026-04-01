from __future__ import annotations

from pathlib import Path

from autoresearch_engine.runtime import execution_lock
from autoresearch_engine.state import create_initial_state


def test_execution_lock_blocks_second_lock(tmp_path: Path) -> None:
    state = create_initial_state(mode="compat", repo_path=str(tmp_path), phase="setup")
    state.run_tag = "mar5"

    with execution_lock(state):
        try:
            with execution_lock(state):
                raise AssertionError("second lock should not succeed")
        except RuntimeError as error:
            assert "run_lock_exists" in str(error)
