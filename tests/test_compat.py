from __future__ import annotations

from pathlib import Path

from autoresearch_engine.compat import (
    ResultsRow,
    append_results_row,
    init_results_tsv,
    parse_run_log_summary_text,
)
from autoresearch_engine.layout import build_branch_name


def test_parse_run_log_summary_text_extracts_original_metrics() -> None:
    summary = parse_run_log_summary_text(
        """
        ---
        val_bpb:          0.997900
        training_seconds: 300.1
        total_seconds:    325.9
        peak_vram_mb:     45060.2
        mfu_percent:      39.80
        total_tokens_M:   499.6
        num_steps:        953
        num_params_M:     50.3
        depth:            8
        """
    )

    assert summary.val_bpb == 0.9979
    assert summary.peak_vram_mb == 45060.2
    assert summary.num_steps == 953
    assert summary.depth == 8
    assert summary.total_tokens_M == 499.6
    assert summary.num_params_M == 50.3
    assert summary.memory_gb == 44.0
    assert not summary.crashed


def test_results_tsv_helpers_create_and_append_rows(tmp_path: Path) -> None:
    results_path = tmp_path / "results.tsv"

    init_results_tsv(results_path)
    append_results_row(
        results_path,
        ResultsRow(
            commit="a1b2c3d",
            val_bpb=0.9979,
            memory_gb=44.0,
            status="keep",
            description="baseline",
        ),
    )

    content = results_path.read_text(encoding="utf-8")
    assert content.startswith("commit\tval_bpb\tmemory_gb\tstatus\tdescription\n")
    assert "a1b2c3d\t0.997900\t44.0\tkeep\tbaseline\n" in content


def test_build_branch_name_matches_original_shape() -> None:
    assert build_branch_name("Mar 5") == "autoresearch/mar5"
    assert build_branch_name("gpu0", prefix="autoresearch") == "autoresearch/gpu0"
