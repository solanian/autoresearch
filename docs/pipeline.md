# Autoresearch Pipeline

## 상태 전이

현재 execution graph 는 아래 순서를 따릅니다.

```text
setup
-> baseline
-> mutate
-> commit
-> run
-> parse
-> decide
-> apply
-> record
-> stop_check
-> mutate ... 반복
```

## 환경 모델

### 1. loop environment

- `intake-init`, `supervise` 는 대상 repo 아래 `.autoresearch/loop-venv` 를 bootstrap 합니다.
- supervisor, mutation command, 상태 저장, inspection 은 이 virtualenv 문맥에서 실행됩니다.

### 2. experiment environment

- generic mode 의 `runner.command` 는 `runner.runtime` 에 따라 실행됩니다.
- 현재 기본값은 `docker` 입니다.
- container 는 workspace 를 `/workspace` 로 mount 하고 그 안에서 runner 를 실행합니다.

## generic run 규약

- `runner.runtime: docker`
  - 실험은 container 내부에서 실행
- `runner.runtime: local`
  - 테스트나 특수 상황에서 로컬 실행 허용
- `workspace.loop_venv.path`
  - loop 전용 virtualenv 위치

## keep / discard 규칙

- `direction: minimize`
  - 더 작아야 keep
- `direction: maximize`
  - 더 커야 keep
- 동일 값 또는 비교 불가
  - 기본 discard
