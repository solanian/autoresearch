# Autoresearch Overview

## 목적

이 서브프로젝트는 Karpathy 스타일 `autoresearch` 실험 루프를 특정 저장소 구조에 묶이지 않는
범용 엔진으로 제공하는 것을 목표로 합니다.

현재 기본 실행 모델은 아래 두 층으로 분리됩니다.

- loop/runtime layer
  - intake, supervisor, mutation, state/ledger 기록
  - 대상 프로젝트 로컬의 `.autoresearch/loop-venv` virtualenv 안에서 실행
- experiment layer
  - 실제 single-run experiment command 실행
  - generic mode 에서는 Docker container 안에서 실행하는 것을 기본값으로 사용

이 구조는 orchestration 의존성과 실험 의존성을 분리하기 위한 것입니다.

## 모드

- generic mode
  - `project.yaml`, `mission.md`, `result.json`, `ledger.jsonl`
- karpathy-compat mode
  - `program.md`, `run.log`, `results.tsv`, `autoresearch/<tag>`

## 현재 구현 범위

현재 구현은 아래를 포함합니다.

- generic / compat 공통 orchestration graph
- persistent `state.json`, `ledger.jsonl`, artifact snapshot
- generic runner 의 Docker runtime
- intake/supervisor 명령의 loop-venv auto bootstrap
- CLI inspection / meta-review surface

## 핵심 원칙

- source of truth 는 여전히 git / `run.log` / `results.tsv` / `result.json` / workspace 파일시스템입니다.
- LangGraph state 는 orchestration 상태이며, 실험 결과의 진실을 대체하지 않습니다.
- loop 와 experiment 의 환경을 분리해 실험 재현성과 운영 안정성을 높입니다.
