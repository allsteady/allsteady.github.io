# fin-dashboard History

`allsteady.github.io`의 달러 확보 · 금·은 대시보드(`fin-dashboard.html`)에서 **끝나고 검증까지 마친 변경**을
남긴다. 앞으로 할 일은 [fin-dashboard_RoadMap.md](fin-dashboard_RoadMap.md), 작은 개선 거리는
[fin-dashboard_Backlog.md](fin-dashboard_Backlog.md)에 있다.

- ID: `CH-YYYYMMDD-NNN`(완료일 8자리 + 3자리 일련번호). 계획(RM)·백로그(BL)에서 올라온 항목은 원래 ID를 그대로 쓴다.
- 표의 `영향 문서`는 이 변경으로 함께 고친 문서다. 커밋 메시지의 `Docs-Impact`(README · Architecture · DDL)와 같은 뜻으로 읽는다.
- `검증 방법·결과`는 "무엇으로 확인했고 결과가 어땠는지"를 적는다. 숫자와 명령이 있으면 그대로 적는다.
- 아직 커밋하지 않은 작업의 해시는 적지 않는다(`(커밋 예정)`으로 둔다).
- 2026-12-16 이전 커밋은 저장소에 검증 기록·CI가 없던 시기의 것이다. 그 행의 `검증 방법·결과`는 완료 당시 기록이
  아니라 **2026-12-16에 현재 배포본으로 다시 확인한 결과**를 적는다.

| ID | 완료일 | 변경 내용 | 출처 | 검증 방법·결과 | 영향 문서 | PR·참고 링크 |
|---|---|---|---|---|---|---|
| CH-20261215-001 | 2026-12-15 | `fin-dashboard.html` 최초 추가 — 달러 확보·금·은 대시보드(Supabase Auth + RLS, Chart.js, 1,601줄) | 커밋 7f5f35d | 2026-12-16 `cd fx-dashboard-build && python3 verify_dashboard.py --static-only` → 118건 중 118건 통과, 항목 21개 중 21개 통과(현재 배포본 기준) | 없음(문서 미도입 시기) | 7f5f35d |
| CH-20261215-002 | 2026-12-15 | 축 라벨·VIX 라인·수급 막대·점수 축 이름 정리, 외국인 수급을 시가총액 대비 비율 라인과 각주 요약으로 변경 | 커밋 c93c6b5, 1ef567a | 2026-12-16 같은 정적 검사 118/118 통과. `panel.fx` 6/6(환율·이동평균 구성) 포함 | 없음(문서 미도입 시기) | c93c6b5, 1ef567a |
| CH-20261215-003 | 2026-12-15 | 빈 상태 오버레이가 차트 hover·touch를 막던 문제 수정 | 커밋 3eff346 | 2026-12-16 같은 정적 검사 118/118 통과. hover·touch 동작은 headless 브라우저 실행 검사 항목이라 이번에는 정적 검사만 재확인 | 없음(문서 미도입 시기) | 3eff346 |
| CH-20261215-004 | 2026-12-15 | 한·미 M2 전년동월비 KPI·패널 추가, VIX 5단계 안내표와 배지, 5카드 KPI 그리드 | 커밋 88eebaa, 6205c63 | 2026-12-16 같은 정적 검사 118/118 통과. `kpi.m2-triple` 6/6 · `kpi.vix-tiers` 8/8 · `panel.m2` 5/5 | 없음(문서 미도입 시기) | 88eebaa, 6205c63 |
| CH-20261215-005 | 2026-12-15 | 로그인 화면 등대 엠블럼, 헤더 📋 MD 복사 버튼, 실질금리·기대인플레·미국 신용 섹션(패널 6·7) 추가 | 커밋 fa4b551 | 2026-12-16 같은 정적 검사 118/118 통과. `header.md-copy` 7/7 · `panel.real-credit` 7/7 · `markdown.sections` 11/11 | 없음(문서 미도입 시기) | fa4b551 |
| CH-20261215-006 | 2026-12-15 | 표시 자릿수 정리(콜금리 3자리·신용 백분위 1자리), 마크다운 표 간격과 M2 섹션 앞 빈 줄, 백분위 창 라벨을 실제 창 기준으로 수정 | 커밋 891af3d, a02cc3b, 280c46a | 2026-12-16 같은 정적 검사 118/118 통과. 현재 배포본의 `security.no-secrets` 5/5(비밀값 0건) | 없음(문서 미도입 시기) | 891af3d, a02cc3b, 280c46a |
| CH-20261216-001 | 2026-12-16 | 문서 체계 도입 — `docs/` RoadMap·Backlog·History 템플릿, `docs/Architecture.md`, `schema/ddl_supabase.md`, `README.md`(설치·사용·6단계 규칙), `.githooks/pre-commit`+`commit-msg`(기존 로컬 훅 체인 지원), `scripts/verify_commit_docs.py`(`--hook`·`--check`·`--ci`), CI 예시 `docs/ci-docs-check.yml.example` | 2026-12-16 문서·훅 구축 작업 | 임시 클론(저장소 복사본)에서 9개 시나리오와 규칙 위반 차단·기존 훅 체인·훅 우회 검출을 실제 `git commit`·스크립트 실행으로 확인 — 확인 62건 중 62건 통과. 같은 저장소에서 `--check`·`--ci` 재실행 통과, `--no-verify` 우회 커밋은 `--ci`가 실패로 검출 | README.md, docs/Architecture.md, schema/ddl_supabase.md | (커밋 예정) |
| CH-20261216-002 | 2026-12-16 | fin-dashboard v5 1페이지 통합 — v5 상단(평가·최신 환율 기준일 분리, v4 vs v5 후보 병행 비교 68.57점·98% vs 70.64점·100%, 운영 미전환), 통합 인사이트 MACRO-01~10, v5 거시 패널 6종(신용 OAS 3년 백분위·순유동성 수요일 시점 일치+4주 기여도·실물 Sahm·실업수당·PMI 불가·한국 경상수지/GDP·반도체 기여도·단기외채·글로벌 통화 아시아 바스켓 CNY 대체·원화 상대강도·금은비 10Y·20Y 일별 이력부족 분리), 데이터 품질·스냅샷 ID 바, KPI·패널 25개 ? 도움말 토글(aria-expanded), v5 테이블 미연동(RM-011 전) 하위 호환 로딩, MD 복사 v5 요약 | 2026-12-16 v5 대시보드 구현 요청 | fx-dashboard-build check_syntax.py 이상 없음 · build.py --check 섹션 59개·금지 문자열 0건 · verify_dashboard.py 354/354 통과(항목 35개 = 기존 21개 192/192 유지 + v5 14개 162건, 정적 190·실행 164, 장면 7개: 라이트/다크·모바일 390px 오버플로 0·? 도움말 25개 토글·v5 미연동/테이블 모드 JS 오류 0) · selftest_contract.py 누락 감지·원복 후 전체 통과 | README.md, docs/Architecture.md, schema/ddl_supabase.md | feat/v5-macro-dashboard |
| CH-20261218-001 | 2026-12-18 | 헤더 `ⓘ` 데이터 동기화 정보 버튼·팝오버 — 로그아웃 바로 왼쪽(테마 버튼과 로그아웃 사이), 클릭 토글·바깥 클릭·Escape 닫힘, 상태 배지(정상 최신/일부 누락/v5 미연동/v5 일부 누락), v4 보고서 생성 시각(reports.generated_at)·v5 스냅샷 생성 시각(evaluation_snapshots.created_at)·대시보드 조회 시각 KST 표기, 전일 기준일 안내 문구, MD 복사에 v5 스냅샷 줄 추가(DB 스키마 변경 없음) | 2026-12-18 승인 방안 2(기존 Supabase 조회 컬럼 재활용) | fx-dashboard-build check_syntax.py 이상 없음 · build.py 섹션 60개·금지 문자열 0건 · verify_dashboard.py --static-only 210/210 통과(항목 36개, header.sync-info 20/20) · Playwright Chromium은 libnspr4.so 등 부재로 실행 불가 → jsdom(테스트 스텁+모의 데이터)으로 5개 장면 132건 통과(토글·바깥 클릭·Escape·배지·KST 시각·MD 복사) · 실행 계약 186건은 미실행 | README.md, docs/Architecture.md | (커밋 예정) |
