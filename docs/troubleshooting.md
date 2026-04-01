# Troubleshooting

## 2026-04-01: `python -m autoresearch_engine` 가 `langgraph` 미설치로 즉시 실패

### 원인

- package `__init__.py` 와 `cli.py` 가 graph/supervisor 계층을 top-level import 하고 있었다.
- loop-venv 를 만들기 전에 이미 `langgraph` import 가 필요해 bootstrap 이 불가능했다.

### 해결

- `__init__.py` 를 lazy export 방식으로 변경했다.
- `cli.py` 도 command branch 별 lazy import 로 변경했다.
- `intake-init`, `supervise` 는 먼저 loop-venv 를 만들고 재실행하도록 바꿨다.

## 2026-04-01: generic runner 기본 실행 환경이 host 와 뒤섞임

### 원인

- 기존 구현은 generic runner 를 항상 host shell 에서 실행했다.

### 해결

- `runner.runtime` / `runner.docker` 계약을 추가했다.
- 기본 템플릿과 normalize 기본값을 Docker 중심으로 바꿨다.
