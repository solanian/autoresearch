from __future__ import annotations

from pathlib import Path
import json

from autoresearch_engine.generic import load_project_config, load_result_json, normalize_project_config, summarize_result


def test_load_project_config_reads_yaml(tmp_path: Path) -> None:
    config_file = tmp_path / "project.yaml"
    config_file.write_text(
        """
schema_version: 1
project:
  name: demo
  description: demo run
runner:
  command: ./run_experiment.sh
  timeout_sec: 600
evaluation:
  result_file: artifacts/result.json
  primary_metric:
    name: val_bpb
    direction: minimize
""".strip()
        + "\n",
        encoding="utf-8",
    )

    config = load_project_config(config_file)

    assert config["project"]["name"] == "demo"
    assert config["evaluation"]["primary_metric"]["name"] == "val_bpb"


def test_load_result_json_reads_summary(tmp_path: Path) -> None:
    result_file = tmp_path / "result.json"
    result_file.write_text(
        json.dumps(
            {
                "primary_metric": {
                    "name": "val_bpb",
                    "value": 0.99,
                    "direction": "minimize",
                }
            }
        ),
        encoding="utf-8",
    )

    result = load_result_json(result_file)

    assert result["primary_metric"]["value"] == 0.99


def test_summarize_result_extracts_primary_metric() -> None:
    config = {
        "evaluation": {
            "primary_metric": {
                "name": "val_bpb",
                "direction": "minimize",
            }
        }
    }
    result = {
        "primary_metric": {
            "name": "val_bpb",
            "value": 0.99,
            "direction": "minimize",
        }
    }

    summary = summarize_result(config, result, "ok")

    assert summary.primary_metric_name == "val_bpb"
    assert summary.primary_metric_value == 0.99


def test_normalize_project_config_fills_defaults() -> None:
    normalized = normalize_project_config(
        {
            "project": {"name": "demo"},
            "runner": {"command": "./run.sh"},
            "evaluation": {"primary_metric": {"name": "val_bpb"}},
        }
    )

    assert normalized["source"]["type"] == "local"
    assert normalized["workspace"]["checkout_strategy"] == "inplace"
    assert normalized["workspace"]["loop_venv"]["path"] == ".autoresearch/loop-venv"
    assert normalized["runner"]["runtime"] == "docker"
    assert normalized["runner"]["docker"]["image"] == "python:3.12-slim"
    assert normalized["evaluation"]["result_file"] == "artifacts/result.json"
