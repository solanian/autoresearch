# Test

## 테스트 목록

- `tests/test_cli.py`
  - CLI 기본 출력
  - intake artifact 생성
  - supervise loop-venv bootstrap
- `tests/test_generic.py`
  - config normalization / loader
- `tests/test_execution.py`
  - virtualenv activation env
  - docker command builder
  - docker runtime dispatch
- `tests/test_langgraph_runtime.py`
  - graph runtime generic/compat 실행
- `tests/test_supervisor.py`
  - supervisor end-to-end 흐름

## 실행 방법

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .[dev]
pytest tests -q
```

## 최신 확인 대상

- loop-venv bootstrap 경로
- generic runner Docker runtime 경로
- generic 테스트 fixture 는 `runner.runtime: local` 로 명시해 Docker 의존 없이 검증
