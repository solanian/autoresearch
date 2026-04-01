# Autoresearch Engine

`autoresearch/` is an independent subproject that provides a generic
autoresearch orchestration engine.

It keeps Karpathy-style shell-native artifacts (`run.log`, `results.tsv`, git)
while also providing a LangGraph-backed runtime for generic and compatibility
modes.

## Layout

```text
autoresearch/
├─ docs/
├─ templates/
├─ src/autoresearch_engine/
└─ tests/
```

## Runtime model

The current default execution model is:

- **research loop / supervisor**: runs inside a project-local virtualenv
  (`<target-repo>/.autoresearch/loop-venv`)
- **experiment runner**: runs inside Docker by default in generic mode

This separates the orchestration environment from the experiment environment.
The loop can keep Python dependencies stable while the experiment itself runs in
an isolated container.

## Scope

The current implementation provides:

- contract dataclasses for project/evaluation/state/ledger records
- run layout generation helpers
- Karpathy-compat helpers for `run.log`, `results.tsv`, and branch naming
- compat executors for branch setup and keep/reset experiment runs
- generic `project.yaml` + `result.json` loaders and runner path
- Docker-backed generic experiment execution
- loop virtualenv bootstrap for intake/supervisor commands
- graph-ready state/adapters/nodes/specs
- compiled LangGraph intake and execution graphs
- persistent runtime state and ledger files for execution runs
- a small CLI skeleton
- docs and starter templates

## Development setup

Create a dev virtualenv for this engine repo:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .[dev]
```

## Quickstart

Show the default run layout:

```bash
PYTHONPATH=src python -m autoresearch_engine paths --project-name demo --run-id run-001
```

Print a blank run state template:

```bash
PYTHONPATH=src python -m autoresearch_engine state-template --project-name demo --run-id run-001
```

Run intake and write starter project artifacts. This auto-bootstraps the target
repo's `.autoresearch/loop-venv` before executing the intake graph:

```bash
PYTHONPATH=src python -m autoresearch_engine intake-init --repo /path/to/project --mode generic
```

Run or resume the execution supervisor. This also auto-bootstraps the target
repo's loop virtualenv:

```bash
PYTHONPATH=src python -m autoresearch_engine supervise --repo /path/to/project --mode generic --run-tag run-001
```

Prepare a Karpathy-style branch run:

```bash
PYTHONPATH=src python -m autoresearch_engine compat-setup --repo . --run-tag mar5
```

Run the current HEAD candidate and keep/reset it:

```bash
PYTHONPATH=src python -m autoresearch_engine compat-run --repo . --description baseline --run-command ./emit_metrics.sh --baseline
```

## Generic project template

The generic template now defaults to Docker for experiment execution:

```yaml
runner:
  command: python run_experiment.py --output artifacts/result.json --log-file artifacts/run.log
  runtime: docker
  docker:
    image: python:3.12-slim
    mount_path: /workspace
```

If you need to bypass loop-venv auto-bootstrap temporarily, set:

```bash
AUTORESEARCH_DISABLE_LOOP_VENV=1
```

## Tests

```bash
. .venv/bin/activate
pytest tests -q
```

Run the LangGraph runtime tests only:

```bash
. .venv/bin/activate
pytest tests/test_langgraph_runtime.py -q
```
