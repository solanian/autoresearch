# Autoresearch Project Contract

## 목적

이 문서는 generic autoresearch v0 에서 사용하는 공식 계약을 설명합니다.

## `project.yaml` v0

예시:

```yaml
schema_version: 1

project:
  name: nanochat
  description: Single-run experiment loop for val_bpb improvement

source:
  type: git
  repo_url: git@github.com:example/project.git
  default_branch: main

workspace:
  checkout_strategy: clone
  editable_paths:
    - train.py
  protected_paths:
    - prepare.py
    - README.md
  root_dir: workspace
  artifact_dir: artifacts
  loop_venv:
    path: .autoresearch/loop-venv

prepare:
  commands:
    - ./scripts/setup.sh
  required: true

runner:
  command: python run_experiment.py --output artifacts/result.json --log-file artifacts/run.log
  working_dir: .
  timeout_sec: 600
  runtime: docker
  environment: {}
  docker:
    image: python:3.12-slim
    mount_path: /workspace
    mount_workspace: true
    use_host_user: true
    run_args: []
    environment: {}

evaluation:
  mode: json_file
  result_file: artifacts/result.json
  primary_metric:
    name: val_bpb
    direction: minimize

policy:
  baseline_required: true
  keep_rule: improve_primary_metric
  retry_on_crash: 1
  max_consecutive_failures: 5
  max_consecutive_noops: 3
  reset_on_discard: true
  commit_on_keep: true
```

## 주요 필드

### `workspace.loop_venv`

- loop orchestration 이 사용할 project-local virtualenv 설정
- 기본 경로는 `.autoresearch/loop-venv`

### `runner.runtime`

- `docker` 또는 `local`
- 기본값은 `docker`

### `runner.docker`

- `image`
  - experiment 를 실행할 container image
- `mount_path`
  - host workspace 를 container 안에 mount 하는 위치
- `mount_workspace`
  - workspace mount 여부
- `use_host_user`
  - 생성 파일 권한 정합성을 위해 host uid/gid 사용 여부
- `run_args`
  - `docker run` 에 전달할 추가 인자
- `environment`
  - container 안에 주입할 환경 변수

## 실행 책임 분리

- loop / supervisor / mutation orchestration
  - virtualenv
- actual experiment run
  - Docker container
