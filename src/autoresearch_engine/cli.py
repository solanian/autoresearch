from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Sequence

from autoresearch_engine.execution import build_virtualenv_activation_env, ensure_loop_venv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autoresearch-engine")
    subparsers = parser.add_subparsers(dest="command", required=True)

    paths_parser = subparsers.add_parser("paths", help="Print the default run layout as JSON")
    paths_parser.add_argument("--project-name", required=True)
    paths_parser.add_argument("--run-id", required=True)
    paths_parser.add_argument("--root", default="runs")

    state_parser = subparsers.add_parser("state-template", help="Print a blank run-state template")
    state_parser.add_argument("--project-name", required=True)
    state_parser.add_argument("--run-id", required=True)

    branch_parser = subparsers.add_parser("branch-name", help="Print a Karpathy-style branch name")
    branch_parser.add_argument("--run-tag", required=True)
    branch_parser.add_argument("--prefix", default="autoresearch")

    parse_log_parser = subparsers.add_parser("parse-log", help="Parse original autoresearch run.log output")
    parse_log_parser.add_argument("--log-file", required=True)

    init_results_parser = subparsers.add_parser("init-results", help="Create an original-style results.tsv")
    init_results_parser.add_argument("--path", required=True)

    append_results_parser = subparsers.add_parser("append-result", help="Append a row to results.tsv")
    append_results_parser.add_argument("--path", required=True)
    append_results_parser.add_argument("--commit", required=True)
    append_results_parser.add_argument("--val-bpb", required=True, type=float)
    append_results_parser.add_argument("--memory-gb", required=True, type=float)
    append_results_parser.add_argument("--status", required=True)
    append_results_parser.add_argument("--description", required=True)

    compat_setup_parser = subparsers.add_parser("compat-setup", help="Prepare a Karpathy-style branch run")
    compat_setup_parser.add_argument("--repo", default=".")
    compat_setup_parser.add_argument("--run-tag", required=True)
    compat_setup_parser.add_argument("--base-branch", default="master")
    compat_setup_parser.add_argument("--results-file", default="results.tsv")
    compat_setup_parser.add_argument("--branch-prefix", default="autoresearch")

    compat_run_parser = subparsers.add_parser("compat-run", help="Run the current HEAD candidate and keep/reset it")
    compat_run_parser.add_argument("--repo", default=".")
    compat_run_parser.add_argument("--description", required=True)
    compat_run_parser.add_argument("--run-command", default="uv run train.py")
    compat_run_parser.add_argument("--run-log", default="run.log")
    compat_run_parser.add_argument("--results-file", default="results.tsv")
    compat_run_parser.add_argument("--timeout-sec", default=600, type=int)
    compat_run_parser.add_argument("--baseline", action="store_true")

    intake_parser = subparsers.add_parser("intake-init", help="Run the intake flow and write project artifacts")
    intake_parser.add_argument("--repo", default=".")
    intake_parser.add_argument("--mode", choices=["compat", "generic"], default="generic")
    intake_parser.add_argument("--answers-file")
    intake_parser.add_argument("--non-interactive", action="store_true")
    intake_parser.add_argument("--loop-venv", default=".autoresearch/loop-venv")

    supervise_parser = subparsers.add_parser("supervise", help="Run or resume the execution supervisor")
    supervise_parser.add_argument("--repo", default=".")
    supervise_parser.add_argument("--mode", choices=["compat", "generic"], default="compat")
    supervise_parser.add_argument("--run-tag", default="run-001")
    supervise_parser.add_argument("--phase", default="setup")
    supervise_parser.add_argument("--max-iterations", default=1, type=int)
    supervise_parser.add_argument("--answers-file")
    supervise_parser.add_argument("--state-file")
    supervise_parser.add_argument("--resume", action="store_true")
    supervise_parser.add_argument("--loop-venv", default=".autoresearch/loop-venv")

    inspect_state_parser = subparsers.add_parser("inspect-state", help="Inspect a persisted state.json")
    inspect_state_parser.add_argument("--state-file", required=True)

    inspect_ledger_parser = subparsers.add_parser("inspect-ledger", help="Inspect ledger entries")
    inspect_ledger_parser.add_argument("--ledger-file", required=True)
    inspect_ledger_parser.add_argument("--limit", default=10, type=int)
    inspect_ledger_parser.add_argument("--kind")

    inspect_artifacts_parser = subparsers.add_parser("inspect-artifacts", help="Inspect a snapshot artifact directory")
    inspect_artifacts_parser.add_argument("--snapshot-dir", required=True)

    compare_history_parser = subparsers.add_parser("compare-history", help="Compare recent record history")
    compare_history_parser.add_argument("--ledger-file", required=True)
    compare_history_parser.add_argument("--limit", default=10, type=int)

    meta_review_parser = subparsers.add_parser("meta-review", help="Run generic meta-loop review")
    meta_review_parser.add_argument("--repo", default=".")
    meta_review_parser.add_argument("--ledger-file", required=True)
    meta_review_parser.add_argument("--limit", default=5, type=int)
    meta_review_parser.add_argument("--apply", action="store_true")

    return parser



def _resolve_loop_venv_path(repo_path: str | Path, loop_venv: str | Path) -> Path:
    candidate = Path(loop_venv)
    if candidate.is_absolute():
        return candidate.resolve()
    return (Path(repo_path).resolve() / candidate).resolve()



def _engine_project_root() -> Path:
    return Path(__file__).resolve().parents[2]



def _maybe_reexec_in_loop_venv(args: argparse.Namespace, argv: Sequence[str]) -> int | None:
    if args.command not in {"intake-init", "supervise"}:
        return None
    if os.environ.get("AUTORESEARCH_DISABLE_LOOP_VENV", "").lower() in {"1", "true", "yes", "on"}:
        return None

    loop_venv_path = _resolve_loop_venv_path(args.repo, args.loop_venv)
    if os.environ.get("AUTORESEARCH_LOOP_VENV_ACTIVE") == str(loop_venv_path):
        return None

    loop_venv = ensure_loop_venv(loop_venv_path, _engine_project_root())
    env = build_virtualenv_activation_env(loop_venv.path)
    env["AUTORESEARCH_LOOP_VENV_ACTIVE"] = loop_venv.path
    completed = subprocess.run(
        [loop_venv.python_path, "-m", "autoresearch_engine", *argv],
        check=False,
        env=env,
    )
    return completed.returncode



def main(argv: Sequence[str] | None = None) -> int:
    argv_list = list(argv) if argv is not None else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv_list)

    maybe_reexec_code = _maybe_reexec_in_loop_venv(args, argv_list)
    if maybe_reexec_code is not None:
        return maybe_reexec_code

    if args.command == "paths":
        from autoresearch_engine.layout import build_run_layout

        layout = build_run_layout(root=args.root, project_name=args.project_name, run_id=args.run_id)
        print(json.dumps(layout.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "state-template":
        from autoresearch_engine.contracts import build_state_template

        state = build_state_template(project_name=args.project_name, run_id=args.run_id)
        print(json.dumps(state.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "branch-name":
        from autoresearch_engine.layout import build_branch_name

        print(build_branch_name(run_tag=args.run_tag, prefix=args.prefix))
        return 0

    if args.command == "parse-log":
        from autoresearch_engine.compat import parse_run_log_summary_file

        summary = parse_run_log_summary_file(args.log_file)
        print(json.dumps(summary.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "init-results":
        from autoresearch_engine.compat import init_results_tsv

        init_results_tsv(args.path)
        return 0

    if args.command == "append-result":
        from autoresearch_engine.compat import ResultsRow, append_results_row

        append_results_row(
            args.path,
            ResultsRow(
                commit=args.commit,
                val_bpb=args.val_bpb,
                memory_gb=args.memory_gb,
                status=args.status,
                description=args.description,
            ),
        )
        return 0

    if args.command == "compat-setup":
        from autoresearch_engine.executor import compat_setup

        result = compat_setup(
            repo_path=args.repo,
            run_tag=args.run_tag,
            base_branch=args.base_branch,
            results_file=args.results_file,
            branch_prefix=args.branch_prefix,
        )
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "compat-run":
        from autoresearch_engine.executor import compat_run

        result = compat_run(
            repo_path=args.repo,
            description=args.description,
            run_command=args.run_command,
            run_log=args.run_log,
            results_file=args.results_file,
            timeout_sec=args.timeout_sec,
            baseline=args.baseline,
        )
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "intake-init":
        from autoresearch_engine.intake import run_intake_session

        initial_answers = {}
        if args.answers_file:
            initial_answers = json.loads(Path(args.answers_file).read_text(encoding="utf-8"))

        if args.non_interactive:
            def _fail_prompt(prompt: str) -> str:
                raise RuntimeError(f"missing required intake answer for prompt: {prompt}")

            prompt_fn = _fail_prompt
        else:
            prompt_fn = input

        state, artifacts = run_intake_session(
            repo_path=args.repo,
            mode=args.mode,
            initial_answers=initial_answers,
            prompt_fn=prompt_fn,
        )
        print(
            json.dumps(
                {
                    "phase": state.phase,
                    "project_config_path": artifacts.project_config_path,
                    "mission_path": artifacts.mission_path,
                    "program_path": artifacts.program_path,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    if args.command == "supervise":
        from autoresearch_engine.supervisor import create_supervisor_state, run_execution_supervisor

        if args.resume or args.state_file:
            if not args.state_file:
                raise RuntimeError("--resume requires --state-file")
            result = run_execution_supervisor(state_file=args.state_file)
        else:
            user_answers = {}
            if args.answers_file:
                user_answers = json.loads(Path(args.answers_file).read_text(encoding="utf-8"))
            state = create_supervisor_state(
                repo_path=args.repo,
                mode=args.mode,
                run_tag=args.run_tag,
                phase=args.phase,
                max_iterations=args.max_iterations,
                user_answers=user_answers,
            )
            result = run_execution_supervisor(initial_state=state)
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "inspect-state":
        from autoresearch_engine.inspection import inspect_state

        print(json.dumps(inspect_state(args.state_file), indent=2, sort_keys=True))
        return 0

    if args.command == "inspect-ledger":
        from autoresearch_engine.inspection import inspect_ledger

        print(json.dumps(inspect_ledger(args.ledger_file, limit=args.limit, kind=args.kind), indent=2, sort_keys=True))
        return 0

    if args.command == "inspect-artifacts":
        from autoresearch_engine.inspection import inspect_artifacts

        print(json.dumps(inspect_artifacts(args.snapshot_dir), indent=2, sort_keys=True))
        return 0

    if args.command == "compare-history":
        from autoresearch_engine.inspection import compare_history

        print(json.dumps(compare_history(args.ledger_file, limit=args.limit), indent=2, sort_keys=True))
        return 0

    if args.command == "meta-review":
        from autoresearch_engine.meta import apply_meta_patch, build_meta_feedback, render_meta_feedback_text

        feedback = build_meta_feedback(args.ledger_file, limit=args.limit)
        if args.apply:
            payload = {
                "feedback": feedback,
                "artifacts": apply_meta_patch(repo_path=args.repo, feedback=feedback),
            }
        else:
            payload = {
                "feedback": feedback,
                "rendered": render_meta_feedback_text(feedback),
            }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2
