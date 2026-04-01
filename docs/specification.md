# Specification

## 이번 변경 목표

- autoresearch loop 자체는 virtualenv 에서 실행되도록 만든다.
- generic mode 실험 실행은 Docker container 를 기본값으로 사용한다.
- CLI bootstrap 이 dependency 미설치 상태에서도 loop-venv 를 먼저 만들 수 있어야 한다.

## 수용 기준

- `intake-init`, `supervise` 실행 시 대상 repo 아래 `.autoresearch/loop-venv` 를 사용할 수 있다.
- generic `project.yaml` 기본 템플릿이 Docker runner 를 표현한다.
- generic runner 가 `runner.runtime: docker` 를 해석해 `docker run` 으로 실행한다.
- trivial CLI/import 경로가 graph dependency 부재로 즉시 깨지지 않는다.
