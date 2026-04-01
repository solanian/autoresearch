# Autoresearch Vision

## 궁극적 목표

이 서브프로젝트의 궁극적 목표는 아래 두 가지를 동시에 만족하는 것입니다.

1. Karpathy 원본 `autoresearch` 의 동작 철학을 유지한다.
2. 연구 파이프라인 성격을 가진 작업이라면 어느 저장소에도 적용 가능한 범용 엔진으로 확장한다.

즉 목표는 단순히 원본을 복제하는 것도 아니고, 원본의 철학을 버리고 추상 프레임워크만 만드는 것도 아닙니다.

우리가 지키려는 원칙은 다음과 같습니다.

- 실험의 진실은 git / 로그 / 결과 파일 / workspace 파일시스템에 둔다.
- LLM 은 연구자 역할을 맡고, loop 강제와 상태 전이는 코드가 맡는다.
- baseline, commit, run, parse, keep/reset, record 같은 불변식을 엔진이 강제한다.
- compat mode 와 generic mode 를 같은 orchestration 뼈대에서 다룬다.

## 설계 철학

### 1. Original-first

원본 호환 경로에서는 아래 표면을 유지합니다.

- `program.md`
- `run.log`
- `results.tsv`
- `autoresearch/<tag>` branch

이것은 단순 취향이 아니라, 원본이 가진 투명성과 디버깅 용이성을 유지하기 위한 선택입니다.

현재 구현은 여기에 더해 아래 원칙도 직접 반영합니다.

- `compat` 경로에서는 기본적으로 `train.py` 외 수정 금지
- `prepare.py`, dependency 파일 수정은 위반으로 간주
- `program.md` 는 base branch, runner command, primary metric, protected surface, soft constraint 를 실제 입력값으로 생성

### 2. Shell-native Source of Truth

그래프 상태는 orchestration 용입니다.
최종 진실은 아래에 둡니다.

- git branch / commit
- `run.log`
- `results.tsv`
- `result.json`
- workspace 파일

LangGraph 는 이 진실을 대체하지 않고 감독합니다.

### 3. Strict Loop Invariants

다음은 프롬프트에 맡기지 않고 코드가 강제해야 합니다.

- baseline 전 mutate 금지
- commit 없이 run 금지
- 결과 파싱 전 decide 금지
- record 전 다음 iteration 금지
- discard 시 reset 필수

### 4. Portable Research Contract

범용 경로에서는 아래 계약만 맞으면 프로젝트 종류와 무관하게 붙을 수 있어야 합니다.

- `project.yaml`
- `mission.md`
- runner command
- `result.json`
- primary metric

이 계약이 있으면 training, benchmark, evaluation, tuning 같은 다양한 연구 파이프라인에 대응할 수 있습니다.

## 최종적으로 만들고 싶은 것

최종 시스템은 아래 계층으로 나뉩니다.

1. intake layer
  - 사용자 질문을 통해 프로젝트 계약 생성
2. execution layer
  - baseline -> mutate -> commit -> run -> parse -> decide -> apply -> record
3. adapter layer
  - compat / generic / future-specialized adapters
4. persistence layer
  - state, ledger, artifacts, results
5. orchestration layer
  - LangGraph runtime + long-running supervisor

## 성공 기준

다음이 가능해지면 비전에 상당히 도달한 것입니다.

- Karpathy-style run 을 graph runtime 으로 엄밀하게 돌릴 수 있다
- generic project 설정만으로 다른 저장소에서도 같은 loop 를 재사용할 수 있다
- crash/noop/retry/stop 정책이 코드로 강제된다
- 사람이 자고 있어도 loop 가 이탈하지 않는다
- 나중에 왜 keep/discard 됐는지 기록으로 복원할 수 있다

## 비목표

현재 비목표는 아래입니다.

- 즉시 분산 multi-node 연구 시스템 구현
- 고급 UI/대시보드 우선 개발
- 실험 공간 탐색 최적화 알고리즘 자체 구현
- 모든 프로젝트 타입을 처음부터 완벽히 지원
