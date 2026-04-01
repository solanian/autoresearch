from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
import os
import subprocess
import sys
from typing import Any


@dataclass(slots=True)
class LoopVirtualEnv:
    path: str
    python_path: str
    pip_path: str
    stamp_file: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _venv_bin_dir(venv_path: str | Path) -> Path:
    path = Path(venv_path)
    return path / ("Scripts" if os.name == "nt" else "bin")


def build_virtualenv_activation_env(
    venv_path: str | Path,
    *,
    base_env: dict[str, str] | None = None,
) -> dict[str, str]:
    resolved = str(Path(venv_path).resolve())
    env = dict(os.environ if base_env is None else base_env)
    bin_dir = str(_venv_bin_dir(resolved))
    existing_path = env.get("PATH", "")
    env["PATH"] = f"{bin_dir}{os.pathsep}{existing_path}" if existing_path else bin_dir
    env["VIRTUAL_ENV"] = resolved
    env.pop("PYTHONHOME", None)
    return env


def ensure_loop_venv(
    venv_path: str | Path,
    engine_project_root: str | Path,
    *,
    install_dev: bool = False,
) -> LoopVirtualEnv:
    resolved_path = Path(venv_path).resolve()
    engine_root = Path(engine_project_root).resolve()
    python_path = _venv_bin_dir(resolved_path) / "python"
    pip_path = _venv_bin_dir(resolved_path) / "pip"
    stamp_file = resolved_path / ".autoresearch-install-stamp"

    if not python_path.exists():
        subprocess.run(
            [sys.executable, "-m", "venv", str(resolved_path)],
            check=True,
            capture_output=True,
            text=True,
        )

    extras = "[dev]" if install_dev else ""
    stamp_value = f"{engine_root}::{(engine_root / 'pyproject.toml').stat().st_mtime_ns}::{extras}"
    current_stamp = stamp_file.read_text(encoding="utf-8").strip() if stamp_file.exists() else ""
    if current_stamp != stamp_value:
        env = build_virtualenv_activation_env(resolved_path)
        subprocess.run(
            [str(python_path), "-m", "pip", "install", "-e", f"{engine_root}{extras}"],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
        stamp_file.write_text(stamp_value + "\n", encoding="utf-8")

    return LoopVirtualEnv(
        path=str(resolved_path),
        python_path=str(python_path),
        pip_path=str(pip_path),
        stamp_file=str(stamp_file),
    )


def build_docker_run_command(
    *,
    command: str,
    repo_path: str | Path,
    working_dir: str = ".",
    docker: dict[str, Any] | None = None,
    environment: dict[str, str] | None = None,
) -> list[str]:
    config = dict(docker or {})
    image = str(config.get("image", "")).strip()
    if not image:
        raise ValueError("docker runner requires runner.docker.image")

    mount_path = str(config.get("mount_path", "/workspace"))
    container_root = PurePosixPath(mount_path)
    relative_workdir = working_dir.strip() if working_dir else "."
    container_workdir = container_root if relative_workdir in {".", ""} else container_root.joinpath(*Path(relative_workdir).parts)

    command_list: list[str] = ["docker", "run", "--rm"]
    if bool(config.get("use_host_user", True)) and hasattr(os, "getuid") and hasattr(os, "getgid"):
        command_list.extend(["--user", f"{os.getuid()}:{os.getgid()}"])
    if bool(config.get("mount_workspace", True)):
        command_list.extend(["-v", f"{Path(repo_path).resolve()}:{mount_path}"])
    for key, value in (environment or {}).items():
        command_list.extend(["-e", f"{key}={value}"])
    command_list.extend(["-w", str(container_workdir)])
    command_list.extend([str(item) for item in config.get("run_args", [])])
    command_list.extend([image, "sh", "-lc", command])
    return command_list


def run_shell_command(
    repo_path: str | Path,
    command: str,
    log_file: str | Path,
    timeout_sec: int,
    *,
    runtime: str = "local",
    working_dir: str = ".",
    environment: dict[str, str] | None = None,
    docker: dict[str, Any] | None = None,
) -> str:
    output = Path(log_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    env = None if environment is None else {str(key): str(value) for key, value in environment.items()}
    host_workdir = Path(repo_path) if working_dir in {"", "."} else Path(repo_path) / working_dir

    with output.open("w", encoding="utf-8") as handle:
        try:
            if runtime == "local":
                completed = subprocess.run(
                    command,
                    cwd=host_workdir,
                    shell=True,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    timeout=timeout_sec,
                    check=False,
                    text=True,
                    env=env,
                )
            elif runtime == "docker":
                docker_command = build_docker_run_command(
                    command=command,
                    repo_path=repo_path,
                    working_dir=working_dir,
                    docker=docker,
                    environment=environment,
                )
                completed = subprocess.run(
                    docker_command,
                    cwd=repo_path,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    timeout=timeout_sec,
                    check=False,
                    text=True,
                )
            else:
                raise ValueError(f"unsupported runtime: {runtime}")
        except subprocess.TimeoutExpired:
            return "timeout"
    return "ok" if completed.returncode == 0 else "error"
