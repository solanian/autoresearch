from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from autoresearch_engine.execution import build_docker_run_command, build_virtualenv_activation_env
from autoresearch_engine.generic import run_generic_command


def test_build_virtualenv_activation_env_sets_virtual_env_and_path(tmp_path: Path) -> None:
    venv_path = tmp_path / "loop-venv"
    env = build_virtualenv_activation_env(venv_path, base_env={"PATH": "/usr/bin"})

    assert env["VIRTUAL_ENV"] == str(venv_path.resolve())
    assert env["PATH"].startswith(str((venv_path / "bin").resolve()))


def test_build_docker_run_command_mounts_workspace_and_workdir(tmp_path: Path) -> None:
    command = build_docker_run_command(
        command="python run_experiment.py",
        repo_path=tmp_path,
        working_dir="subdir",
        docker={
            "image": "python:3.12-slim",
            "mount_path": "/workspace",
            "mount_workspace": True,
            "use_host_user": False,
            "run_args": ["--network", "host"],
        },
        environment={"FOO": "bar"},
    )

    assert command[:3] == ["docker", "run", "--rm"]
    assert f"{tmp_path.resolve()}:/workspace" in command
    assert command[-3:] == ["python:3.12-slim", "sh", "-lc", "python run_experiment.py"][-3:]
    assert "/workspace/subdir" in command
    assert "FOO=bar" in command
    assert "--network" in command


def test_run_generic_command_uses_docker_runtime(tmp_path: Path, monkeypatch) -> None:
    log_file = tmp_path / "artifacts" / "run.log"
    captured: dict[str, object] = {}

    def fake_run(command, cwd, stdout, stderr, timeout, check, text):
        captured["command"] = command
        captured["cwd"] = cwd
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr("autoresearch_engine.execution.subprocess.run", fake_run)

    status = run_generic_command(
        repo_path=tmp_path,
        command="python run_experiment.py",
        log_file=log_file,
        timeout_sec=30,
        runtime="docker",
        working_dir=".",
        environment={"FOO": "bar"},
        docker={"image": "python:3.12-slim", "use_host_user": False},
    )

    assert status == "ok"
    assert captured["command"][:3] == ["docker", "run", "--rm"]
    assert captured["cwd"] == tmp_path
