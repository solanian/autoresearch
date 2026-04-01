from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
import os
import signal
from typing import Any, Iterator

from autoresearch_engine.persistence import ensure_state_paths, save_state
from autoresearch_engine.state import AutoresearchGraphState


@dataclass(slots=True)
class RuntimeLock:
    lock_file: str
    pid: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def lock_file_path(state: AutoresearchGraphState) -> Path:
    ensure_state_paths(state)
    return Path(state.state_file).with_suffix(".lock")


@contextmanager
def execution_lock(state: AutoresearchGraphState) -> Iterator[RuntimeLock]:
    lock_path = lock_file_path(state)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        raise RuntimeError(f"run_lock_exists:{lock_path}")
    lock_path.write_text(str(os.getpid()), encoding="utf-8")
    try:
        yield RuntimeLock(lock_file=str(lock_path), pid=os.getpid())
    finally:
        lock_path.unlink(missing_ok=True)


@contextmanager
def signal_safe_state_flush(state: AutoresearchGraphState) -> Iterator[None]:
    previous_handlers: dict[int, Any] = {}

    def _handler(signum, _frame):
        state.phase = "signal_interrupt"
        state.stop_reason = f"signal_{signum}"
        save_state(state)
        raise KeyboardInterrupt(f"received signal {signum}")

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[sig] = signal.getsignal(sig)
        signal.signal(sig, _handler)
    try:
        yield
    finally:
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)
