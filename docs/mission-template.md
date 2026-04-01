# Autoresearch Mission Template

## 목적

`mission.md` 는 이번 autoresearch run 전체에 대한 reasoning 을 남기는 문서입니다.
프로젝트 계약(`project.yaml`) 과 달리, 이 문서는 이번 run 의 목표와 가정을 기록합니다.

## 역할 분리

- `project.yaml`
  - 프로젝트를 어떻게 실행할지
- `mission.md`
  - 이번 run 에서 무엇을 증명하거나 개선하려는지

## 권장 템플릿

```md
# Mission

Goal
- Reduce `<primary metric>` under fixed `<budget>`.

Assumptions
- ...
- ...

Constraints
- ...
- ...

Allowed Changes
- ...
- ...

Disallowed Changes
- ...
- ...

Success Criteria
- Primary metric improves.
- Runtime remains within budget.

Failure Interpretation
- If the metric worsens, treat the candidate as discard unless a policy override exists.
- If the run crashes, record the cause and do not silently keep the change.
```

## 예시

```md
# Mission

Goal
- Reduce `val_bpb` under a fixed 5-minute training budget.

Assumptions
- `train.py` is the primary optimization surface.
- Dataset preparation is fixed and should not be changed in this run.

Constraints
- No new dependencies.
- Keep wall-clock runtime within 600 seconds.

Allowed Changes
- Model hyperparameters in `train.py`
- Training schedule and regularization in `train.py`

Disallowed Changes
- `prepare.py`
- Dataset contents
- External service or infrastructure configuration

Success Criteria
- `val_bpb` decreases compared with the last kept baseline.
- Peak memory does not regress materially.

Failure Interpretation
- Higher `val_bpb` means the candidate should be discarded.
- Crash or timeout means the candidate should not be promoted.
```

## iteration reasoning 과의 관계

`mission.md` 는 run-level reasoning 입니다.
각 iteration 에서는 아래 항목을 별도로 ledger 에 기록합니다.

- `hypothesis`
- `change_summary`
- `expected_effect`
- `outcome_interpretation`

즉:

- `mission.md`
  - 이번 run 전체의 방향
- `ledger.jsonl`
  - 각 시도마다의 구체적 가설과 해석
