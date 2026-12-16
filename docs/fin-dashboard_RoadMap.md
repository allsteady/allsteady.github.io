# fin-dashboard RoadMap

`allsteady.github.io`의 달러 확보 · 금·은 대시보드(`fin-dashboard.html`)에서 **앞으로 할 일**을 관리한다.
지금 한 일은 [fin-dashboard_History.md](fin-dashboard_History.md), 작게 고칠 거리는
[fin-dashboard_Backlog.md](fin-dashboard_Backlog.md)에 적는다.

- 문서 체계와 커밋 전 검증 규칙은 [../README.md](../README.md) 5~10장을 본다.
- ID: `RM-NNN`(3자리 일련번호). 상태: `계획` · `진행` · `완료`.
- 작업을 끝내면 상태를 `완료`로 바꾸고, 커밋 메시지에 `Docs-Done: RM-NNN` 과 `Docs-Verify: <검증 방법·결과>` 를
  적는다. 훅이 그 행을 History로 옮기고 이 표에서 지운다(자동 스테이징은 하지 않는다).
- 우선순위는 `높음` · `중간` · `낮음` 세 단계만 쓴다.

| ID | 기능·변경 범위 | 필요 이유 | 완료 기준 | 우선순위 | 상태 | 등록일 | 관련 링크 |
|---|---|---|---|---|---|---|---|
| RM-001 | 문서 체계(`docs/` 3문서)와 커밋 전 검증 훅·검증 스크립트·README 도입 | 2026-12-15~16의 대시보드 커밋 10건은 한 줄짜리 메시지와 128KB 단일 HTML diff만 남아, 무엇을 왜 바꾸고 어떻게 확인했는지가 저장소에 없다. README·아키텍처 문서도 없었다 | RoadMap·Backlog·History 템플릿, `.githooks/pre-commit`+`commit-msg`, `scripts/verify_commit_docs.py`(`--hook`·`--check`·`--ci`), README 5~10장(문서·훅 규칙), Architecture 문서를 만들고 9개 시나리오를 실제 `git commit`으로 확인한 뒤 이 행을 완료로 옮긴다 | 높음 | 진행 | 2026-12-16 | [fin-dashboard_History.md](fin-dashboard_History.md) CH-20261216-001 |
| RM-002 | 배포본과 빌드 소스의 대응을 기록·확인하는 절차 마련 | `fin-dashboard.html`은 저장소 밖 `fx-dashboard-build/`의 산출물인데, 파일 안에 소스 리비전을 나타내는 표시가 없어 지금 배포 중인 파일이 어느 섹션 상태에서 나왔는지 저장소만으로 알 수 없다 | 빌드가 산출물에 소스 리비전(또는 섹션 해시)을 남기고, 저장소의 파일과 대조하는 명령을 README·Architecture에 적는다. 불일치하면 훅 또는 CI가 알린다 | 높음 | 계획 | 2026-12-16 | [Architecture.md](Architecture.md) 7·10장 |
| RM-003 | GitHub Actions로 문서 검증(`--ci`) 켜기 | `.github/workflows/` 가 없어 검증은 로컬 훅뿐이고, `git commit --no-verify` 로 우회하면 아무도 확인하지 않는다. Actions 예시(`docs/ci-docs-check.yml.example`)는 준비되어 있으나 실행된 적이 없다 | `.github/workflows/docs-check.yml` 로 복사해 `master` 푸시와 PR에서 `--ci` 가 돌고, 일부러 규칙을 어긴 커밋에서 실패하는 것을 한 번 확인한다 | 높음 | 계획 | 2026-12-16 | `docs/ci-docs-check.yml.example` |
| RM-004 | 계열 ID 목록을 한 곳에서 관리하고 적재 쪽과 대조 | 페이지 상수(`SERIES_IDS` 11 · `M2_SERIES_IDS` 3 · `MC_SERIES_IDS` 10)가 코드에 박혀 있고, 적재 쪽에서 계열 이름이 바뀌면 차트가 조용히 빈 상태가 된다(오류 상자에 계열 ID만 나열) | 계열 목록을 한 파일(예: JSON)로 옮기고 빌드·검증이 `schema/ddl_supabase.md` 2장과 대조한다. 목록이 어긋나면 검증이 실패한다 | 중간 | 계획 | 2026-12-16 | [../schema/ddl_supabase.md](../schema/ddl_supabase.md) 2장 |
