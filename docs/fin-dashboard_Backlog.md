# fin-dashboard Backlog

`allsteady.github.io`의 달러 확보 · 금·은 대시보드(`fin-dashboard.html`)를 쓰거나 고치다 **발견한 작은 개선 거리**를
적는다. 큰 계획은 [fin-dashboard_RoadMap.md](fin-dashboard_RoadMap.md), 끝난 일은
[fin-dashboard_History.md](fin-dashboard_History.md)에 있다.

- ID: `BL-NNN`(3자리 일련번호). 상태: `대기` · `진행` · `완료`.
- `발견일`은 그 항목을 처음 적은 날(`YYYY-MM-DD`)이다.
- 완료할 때는 RoadMap과 같은 방식으로 커밋 메시지에 `Docs-Done: BL-NNN` 과 `Docs-Verify: <검증 방법·결과>` 를 적는다.
  훅이 History로 옮기고 이 표에서 지운다.
- 여기 항목은 "지금 하지 않기로 한 것"이지 "중요하지 않은 것"이 아니다. 승격할 만하면 RoadMap으로 옮긴다.

| ID | 발견일 | 개선 항목 | 발생 배경·영향 | 완료 기준 | 우선순위 | 상태 | 관련 링크 |
|---|---|---|---|---|---|---|---|
| BL-001 | 2026-12-16 | 사이트 첫 화면(`index.html`)에서 대시보드로 가는 길 만들기 | `index.html`은 2013년 GitHub Pages가 만든 기본 문구 그대로이고 `fin-dashboard` 링크가 없다. 사이트 루트(`https://allsteady.github.io/`)로 들어온 사람은 대시보드 주소를 따로 알아야 한다 | `index.html`에 대시보드 링크(또는 안내 한 줄)를 넣고, 페이지가 여전히 정적으로 뜨는 것을 확인한다 | 중간 | 대기 | `index.html` |
| BL-002 | 2026-12-16 | 루트에 함께 배포되는 예전 정적 자산 정리 범위 결정 | 저장소 833개 파일 중 대부분이 `demo_widget/`(jQuery Mobile 예제)·`tour/`·`interior/`·`libs/`·`resources/` 이고, `master` 루트라서 대시보드와 같은 도메인으로 그대로 배포된다. 저장소·배포 크기와 검색 노출 면에서 부담이다 | 남길 것과 옮길 것(또는 지울 것)을 정하고, 옮길 경우 링크가 깨지지 않는지 확인한다. 결정 내용을 README 1장에 반영 | 낮음 | 대기 | `demo_widget/`, `tour/`, `interior/` |
| BL-003 | 2026-12-16 | 128KB 단일 HTML 커밋의 변경 요약 남기기 | 빌드 산출물을 통째로 커밋하므로 한 줄 수정에도 diff가 커져 리뷰가 어렵다(예: `280c46a` 한 커밋이 파일 전체 재작성으로 보인다) | 커밋 메시지에 바뀐 섹션·영향 범위를 요약하는 방식을 정해 README 6장에 예시로 넣는다 | 중간 | 대기 | `README.md` 6장 |
| BL-004 | 2026-12-16 | CDN 버전을 정확한 버전으로 고정할지 결정 | 페이지는 `chart.js@4` · `@supabase/supabase-js@2` 로 메이저만 고정해, CDN이 마이너를 올리면 검증 없이 동작이 바뀔 수 있다. 반대로 고정하면 보안 패치를 직접 올려야 한다 | 고정 또는 현행 유지 중 하나를 정하고, 정한 내용을 `build.py` 자리표시자와 [Architecture.md](Architecture.md) 3장에 반영한다 | 중간 | 대기 | `fin-dashboard.html` 상단 CDN 2줄 |
| BL-005 | 2026-12-16 | 저장소에 `.gitignore` 추가 | 지금 `.gitignore` 가 없어 빌드 부산물(`dist/`, `tests/artifacts/`, `__pycache__/`)이나 검증 산출물이 실수로 커밋될 수 있다. 빌드 소스는 저장소 밖에 있지만 손으로 복사하는 일이 있다 | `.gitignore` 에 `__pycache__/`, `dist/`, `tests/artifacts/` 등을 넣고, 커밋 전 훅이 무시 대상 파일을 스테이징했는지 알려 주는지 확인 | 낮음 | 대기 | 저장소 루트 |
