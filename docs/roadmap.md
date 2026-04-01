# Autoresearch Roadmap

## 현재 상태

현재 구현은 네 층으로 나뉩니다.

1. compat layer
   - `run.log`, `results.tsv`, branch naming, keep/reset
2. generic layer
   - `project.yaml`, `result.json`, configured runner
3. graph runtime layer
   - intake graph, execution graph, persistence, supervisor
4. environment split layer
   - loop virtualenv bootstrap
   - Docker-backed generic runner execution

## 완료됨

- generic / compat graph runtime 연결
- persistent state / ledger / artifact snapshot
- generic runner Docker backend
- `intake-init`, `supervise` 의 loop-venv auto bootstrap
- lightweight package import / lazy CLI loading 으로 bootstrap 경로 안정화

## 다음 우선순위

1. prepare 단계의 정식 graph 노드화
2. richer inspection / history query UX
3. human approval flow 와 policy surface 강화
4. external runtime integration(systemd/tmux/container ops) 고도화
