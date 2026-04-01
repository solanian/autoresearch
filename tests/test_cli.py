from __future__ import annotations

import json
from pathlib import Path

from autoresearch_engine.cli import main


def test_cli_paths_prints_layout_json(capsys) -> None:
    exit_code = main(
        [
            "paths",
            "--project-name",
            "Demo Project",
            "--run-id",
            "run-001",
            "--root",
            "runs",
        ]
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["project_name"] == "demo-project"
    assert payload["workspace_dir"].endswith("runs/demo-project/run-001/workspace")


def test_cli_state_template_prints_json(capsys) -> None:
    exit_code = main(["state-template", "--project-name", "demo", "--run-id", "run-001"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["project_name"] == "demo"
    assert payload["status"] == "initialized"
    assert payload["best_primary_metric"]["name"] == "unset"


def test_cli_branch_name_prints_karpathy_style_name(capsys) -> None:
    exit_code = main(["branch-name", "--run-tag", "Mar 5"])

    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.out.strip() == "autoresearch/mar5"


def test_cli_parse_log_prints_summary_json(tmp_path: Path, capsys) -> None:
    log_file = tmp_path / "run.log"
    log_file.write_text("val_bpb:          0.997900\npeak_vram_mb:     45060.2\n", encoding="utf-8")

    exit_code = main(["parse-log", "--log-file", str(log_file)])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["val_bpb"] == 0.9979
    assert payload["peak_vram_mb"] == 45060.2


def test_cli_intake_init_writes_artifacts(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.setenv("AUTORESEARCH_DISABLE_LOOP_VENV", "1")
    answers_file = tmp_path / "answers.json"
    answers_file.write_text(
        json.dumps(
            {
                "project_name": "demo",
                "project_description": "demo project",
                "run_command": "./run.sh",
                "metric_name": "val_bpb",
                "metric_direction": "minimize",
                "goal": "Lower val_bpb",
                "constraints": "No new dependencies",
            }
        ),
        encoding="utf-8",
    )

    exit_code = main(
        [
            "intake-init",
            "--repo",
            str(tmp_path),
            "--mode",
            "generic",
            "--answers-file",
            str(answers_file),
            "--non-interactive",
        ]
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert Path(payload["project_config_path"]).exists()
    assert Path(payload["mission_path"]).exists()


def test_cli_supervise_bootstraps_loop_venv(tmp_path: Path, monkeypatch) -> None:
    from types import SimpleNamespace

    captured: dict[str, object] = {}

    def fake_ensure_loop_venv(loop_venv_path, engine_project_root, install_dev=False):
        captured["loop_venv_path"] = str(loop_venv_path)
        captured["engine_project_root"] = str(engine_project_root)
        captured["install_dev"] = install_dev
        return SimpleNamespace(path=str(tmp_path / ".autoresearch" / "loop-venv"), python_path="/tmp/fake-python")

    def fake_subprocess_run(command, check, env):
        captured["command"] = command
        captured["env"] = env
        return SimpleNamespace(returncode=0)

    monkeypatch.delenv("AUTORESEARCH_DISABLE_LOOP_VENV", raising=False)
    monkeypatch.delenv("AUTORESEARCH_LOOP_VENV_ACTIVE", raising=False)
    monkeypatch.setattr("autoresearch_engine.cli.ensure_loop_venv", fake_ensure_loop_venv)
    monkeypatch.setattr("autoresearch_engine.cli.subprocess.run", fake_subprocess_run)

    exit_code = main(["supervise", "--repo", str(tmp_path), "--mode", "generic"])

    assert exit_code == 0
    assert captured["command"][:3] == ["/tmp/fake-python", "-m", "autoresearch_engine"]
    assert captured["loop_venv_path"] == str((tmp_path / ".autoresearch" / "loop-venv").resolve())
    assert captured["env"]["AUTORESEARCH_LOOP_VENV_ACTIVE"] == str((tmp_path / ".autoresearch" / "loop-venv").resolve())
