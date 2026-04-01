# Memory

## 2026-04-01

- 기존 repo 는 generic/compat autoresearch engine skeleton + LangGraph runtime 상태였다.
- 이번 작업에서 loop environment 와 experiment environment 를 분리했다.
- 결정:
  - intake/supervisor 는 target repo 의 `.autoresearch/loop-venv` 를 자동 bootstrap
  - generic experiment runner 기본값은 Docker
  - CLI 와 package root import 는 lazy loading 으로 변경해 bootstrap 선행 가능하게 함

## 2026-04-01 Git workflow

- 이 서브프로젝트를 독립 git repo 로 분리한다.
- upstream 은 `karpathy/autoresearch`, origin 은 `solanian/autoresearch` fork 로 둔다.
- 지속 유지보수용 기본 브랜치는 `solanian-main` 으로 사용한다.

