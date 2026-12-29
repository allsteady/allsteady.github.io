# fin-dashboard 아키텍처

`allsteady.github.io` 저장소의 주 산출물인 `fin-dashboard.html`(달러 확보 · 금·은 대시보드)의 현재 구조를
사실 기준으로 적는다. 2026-12-16 v5 1페이지 변경(`feat/v5-macro-dashboard`, `master` `11ba1c6` 기반)과
2026-12-24~25 2탭 분리(이슈 `#1`)의 빌드 소스 `fx-dashboard-build/`를 직접 확인해 정리했다. 표·제목 번호는 `scripts/verify_commit_docs.py`와 무관하지만, 구조·데이터 경로·디렉터리
구성이 바뀌면 이 문서를 함께 고쳐 스테이징한다(`Docs-Impact: Architecture`).

## 1. 한 줄 요약

빌드 시점에 **정적 HTML 한 파일**로 조립되고, GitHub Pages가 그 파일을 그대로 서빙하며, 브라우저가
**Supabase Auth로 로그인한 세션**으로 Supabase 테이블을 **읽기 전용**으로 조회해 **2탭(탭 1 환전 판단 · 탭 2 거시 환경)**
화면을 **Chart.js**(기존 v4 차트 8개, `<canvas>`)와 **SVG**(v5 거시 패널 6개)로 그린다. 서버 측 코드·서버 렌더링·번들러는 없다. 다만 2026-12-29 장중 참고 환율(배지·커맨드 팔레트·USD 당일 범위)용 Supabase Edge Function 소스 `supabase/functions/live-usdkrw/index.ts` 1개가 저장소에 추가됐고, 브라우저는 로그인 세션 JWT로 그 함수를 호출한다. **함수 배포는 수동 단계이며 이 저장소에서는 배포하지 않는다**(미배포·오류 시 배지 안 `장중 참고 — (일시 오류)`만 표시하고 확정 데이터엔 영향 0). v5 확장 테이블
(RM-011)이 아직 없는 라이브 Supabase에서도 v4 데이터는 정상 렌더링되고 v5 영역은 미연동 안내만 표시한다.

## 2. 배포 구조

```
GitHub 저장소 allsteady/allsteady.github.io (public, master)
        │  push (사람이 직접)
        ▼
GitHub Pages 사용자 사이트  https://allsteady.github.io/   ── master 루트를 그대로 서빙
        │
        └── /fin-dashboard.html   (약 600KB 단일 파일, 2026-12-29 602,761 bytes)
```

- 빌드 단계 없음: 저장소에 들어 있는 파일이 곧 배포본이다. 커밋된 `fin-dashboard.html`이 배포본과 같다.
- `fin-dashboard.html`은 `<meta name="robots" content="noindex, nofollow">` 로 검색 노출을 막는다.
- 사이트 루트에는 예전 정적 자산(`demo_widget/`, `tour/`, `interior/`, `libs/`, `javascripts/`, `stylesheets/`,
  `resources/`, `index.html`, `clipboard.html`, `test.html`, `params.json`)이 함께 배포된다. 대시보드와 무관하다.

## 3. 런타임 구성(브라우저)

```
브라우저
 ├─ CDN 1: https://cdn.jsdelivr.net/npm/chart.js@4        (차트)
 ├─ CDN 2: https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2   (Auth + PostgREST 클라이언트)
 └─ Supabase 프로젝트
      ├─ Auth        : signInWithPassword(이메일·비밀번호) · getSession · onAuthStateChange · signOut
      ├─ PostgREST   : reports · rolling_windows · observations  (SELECT만 · v4 필수)
      │                evaluation_snapshots · insight_results · derived_observations ·
      │                collection_state · metric_definitions  (v5 선택 · RM-011 적용 후 · 없으면 미연동 안내)
      └─ Edge Function : live-usdkrw (GET · Verify JWT ON · Origin https://allsteady.github.io만 · 서버 메모리 120초 TTL)
                         ← 로그인 + 환율 탭(fx) 활성 + document.visibilityState==='visible'일 때만 120초 재귀 setTimeout,
                           응답은 확정 fx-monitor 데이터와 분리된 state.live 에만 둔다(배포는 수동·저장소는 소스만 커밋)
```

- 페이지 안에는 Supabase 프로젝트 URL과 **publishable 키**(`sb_publishable_*`)만 있다. publishable 키는 공개를
  전제로 발급되는 키이고, 실제 데이터 접근은 RLS가 결정한다.
- `sb_secret_*` · `service_role` · 수집 API 키는 페이지에 없다(빌드 스크립트가 금지 문자열로 검사하고,
  `verify_dashboard.py`의 `security.no-secrets` 항목이 2026-12-16 기준 5/5 통과).
- CDN 버전은 메이저 범위만 고정되어 있다(`@4`, `@2`). 마이너 업데이트는 자동으로 적용된다(Backlog `BL-004`).

## 4. 인증과 RLS

1. 첫 진입: `auth.getSession()` → 세션이 없으면 로그인 화면(`#loginView`)만 보이고 앱 셸(`#appView`)은 숨김.
2. 로그인: `signInWithPassword({email, password})`. 실패 메시지는 원인별로 바꿔 보여 준다
   (자격 증명 불일치 / 이메일 미인증 / 시도 과다 / 네트워크).
3. 로그인 후: 상단에 로그인한 이메일과 "읽기 전용"을 표시하고 데이터를 읽는다.
4. 세션 변화: `onAuthStateChange` — `SIGNED_OUT` 이면 차트를 모두 파괴하고 로그인 화면으로 돌아간다.
5. 데이터 접근: 페이지는 `authenticated` 역할의 SELECT를 전제로 동작한다. 권한이 없으면 오류 상자에
   "데이터 접근이 거부되었습니다 … RLS 정책을 확인해 주세요"를 띄운다(코드에 그 문구가 있다).
6. 쓰기 없음: 페이지 코드에는 `insert` · `update` · `upsert` · `delete` 호출이 없다(`chart.update()`만 존재).

익명(`anon`) 역할의 권한 수준은 이 저장소에서 확인할 수 없다(설정이 저장소에 없다). 테이블·컬럼 계약과
RLS 전제는 [../schema/ddl_supabase.md](../schema/ddl_supabase.md)에 적는다.

## 5. 데이터 읽기 경로

| 테이블 | 읽는 내용 | 방식 |
|---|---|---|
| `reports` | `report_id`, `as_of_date`, `generated_at`, `one_line_conclusion`, `score`, `grade`, `verification_status`, `payload_json` | `as_of_date`·`report_id` 내림차순 `limit 1` — 가장 최근 보고서 1행 |
| `rolling_windows` | `series_id`, `window_label`, `window_start`, `window_end`, `rolling_mean`, `observation_count` | 이동평균 대상 7개 `series_id`로 필터 |
| `observations` | `observation_date`, `value` | `series_id`별 조회, 1,000행 단위 페이지네이션(최대 40회), 4개 병렬 워커 |

- 계열은 3묶음으로 나뉜다: 기본 11개(`SERIES_IDS`), M2 3개(`M2_SERIES_IDS`), 실질금리·신용·단기자금 10개
  (`MC_SERIES_IDS`). 합계 24개.
- 탭 2의 투자자 레버리지 패널(`33-load-leverage.js`)은 `observations`에서 원천 4계열(`US_MARGIN_DEBT` · `US_SP500` ·
  `US_NASDAQ` · `US_NFCI_LEVERAGE`)을 추가로 읽는다. 파생 4종(Margin Debt YoY · 고점 대비 DD · ÷S&P 500 · ÷NASDAQ)은
  `44-leverage.js`의 JS 순수 함수로 계산한다(fx-monitor PR #45 `v5_derived.py` 규칙과 동일한 월말 종가 기준, DB 스키마 변경 없음).
- 기본 창은 최근 36개월(`MAX_MONTHS`) + 200일 여유(이동평균 워밍업)다.
- `reports.payload_json`이 화면 문구·표의 원천이고, 계열 값은 `observations`에서 따로 받아 그린다.
- 로딩 순서: 최신 보고서 → 이동평균 → 기본 계열(첫 화면) → 실질금리·신용·단기자금(뒤이어) → v5 확장 테이블(선택). 첫 화면 체감 속도를
  위해 뒤 묶음을 미룬다.
- 일부 계열을 읽지 못하면 오류 상자에 계열 ID를 나열하고 나머지는 그대로 그린다.

### 5.1 v5 확장 테이블(선택 · RM-011 적용 후)

| 테이블 | 읽는 내용 | 방식 |
|---|---|---|
| `evaluation_snapshots` | `snapshot_id`, `evaluation_date`, `evaluation_rate`, `evaluation_rate_date`, `latest_rate`, `latest_rate_date`, `model_version`, `payload_json`, `created_at` | `evaluation_date`·`created_at` 내림차순 `limit 12` — 같은 날짜 중복은 최신 `created_at` 1행만 남기고, `payload_json.validation_inputs.percentile_basis_date === evaluation_date`(VAL-003 일치)인 확정 행 중 최근 2개를 메인(`v5.meta`·`v5.snapshot`)·직전 비교(`v5.prevMeta`·`v5.prevSnapshot`)로 선택. 확정 행보다 더 최신인 시차 행은 `v5.skippedProvisional`에 기록하고 건너뜀. 확정 행이 0건이면 최신 행 폴백(`selectionMode='fallback'`) |
| `insight_results` | `id`, `rule_id`, `rule_version`, `evaluation_date`, `status`, `severity`, `statement_type`, `title`, `evidence_json`, `coverage`, `limitations_json`, `snapshot_id`, `created_at` | `rule_id` ∈ `MACRO-01~10`, `evaluation_date`·`id` 내림차순 `limit 200` — 선택된 스냅샷의 `evaluation_date`와 같은 행을 우선 사용하고(없으면 그 이하 날짜만), 규칙별 첫 행(최신) |
| `derived_observations` | `metric_id`, `observation_date`, `value`, `unit`, `inputs_json`, `status`, `note` | 최신값 3개 주기 창(일 45일·주 60일·월/분기 400일) + 차트용 이력 6개(1,000행 페이지네이션) |
| `collection_state` | `metric_id`, `frequency`, `status`, `last_observation_date`, `observation_count`, `message` | 전체 조회(`limit 200`) — 데이터 품질 바·PMI 불가 표시 |
| `metric_definitions` | `metric_id`, `name_ko`, `area`, `provider`, `frequency`, `catalog_status`, `substitute_for`, `cny_substitute`, `limitation` | 전체 조회(`limit 200`) — CNY 대체 등 한계 문구 |

- 추가로 `observations`에서 v5 원천 계열과 `USDKRW`의 `quality_status`를 읽는다. `quality_status`로 평가 환율(최신
  `validated`)과 최신 환율(장중 잠정 포함)을 분리한다.
- v5 테이블이 없으면(PostgREST `PGRST205` 등) 각 조회 실패를 내부 목록에만 남기고 화면 오류로 올리지 않는다.
  이때 `state.v5.linked=false`, `mode='none'`으로 두고 상단 `#v5NotLinked`·통합 인사이트·6개 패널·품질 바에
  "v5 미연동(RM-011 대기)" 안내를 표시한다.
- v5 테이블이 있고 `evaluation_snapshots`가 있으면 `mode='snapshot'`(상단 v5 운영 기본 점수 vs v4 비교·데이터 품질 집계까지),
  스냅샷만 없으면 `mode='tables'`(insight_results·derived_observations·collection_state로 나머지 영역 조립)이다.
  어느 모드에서도 페이지 JS 오류는 0건이다(검증 장면 `app_v5tables`·`app_v4only`).
### 5.2 장중 참고 환율(Edge Function `live-usdkrw` · 확정 데이터와 분리)

- 호출: `fetch(SUPABASE_URL + '/functions/v1/live-usdkrw', { headers: { Authorization: 'Bearer ' + session.access_token, apikey: SUPABASE_PUBLISHABLE_KEY } })`.
  호출 조건은 **로그인 세션 토큰 있음 + 환율 탭(`state.tab.active === 'fx'`) 활성 + `document.visibilityState === 'visible'`**이고, 120초 재귀 `setTimeout`으로 자동 폴링한다(`setInterval` 미사용). 탭을 바꾸면 일시정지(`liveFxOnTabChange`), `visibilitychange`로 탭이 숨겨지면 일시정지, 로그아웃 시 초기화(`liveFxOnAuthChange(false)`)한다. 수동 `새로고침`은 30초 쿨다운을 둔다.
- 응답은 `state.live`에만 두고 확정 `fx-monitor` 값(`state.report`·`state.v5`·`state.series`·점수·백분위·차트·MD)을 덮어쓰지 않는다. 오류(미배포 404·502·네트워크·fetch 미지원)는 예외를 밖으로 내지 않고 배지 안에 `장중 참고 — (일시 오류)`만 표시하며 이전 응답 값이 있으면 마지막 값을 유지한다.
- Edge Function 소스(`supabase/functions/live-usdkrw/index.ts`): Origin 허용 목록(`https://allsteady.github.io`) 밖의 브라우저 Origin은 403, `OPTIONS` 204, `GET`만 허용. 서버 메모리 캐시 TTL 120초(`Cache-Control: private, max-age=120`, 동시 요청은 in-flight 공유). 1차는 네이버 일괄 `api.stock.naver.com/marketindex/exchange`(majorList 6 + normalList 59 = 65행 중 중복 코드 제거 후 61종, `.DXY`는 major)와 야후 spark `KRW=X` 당일 `regularMarketDayLow/High`(`usdDayRange`)를 병렬 조회, 실패 시 2차 야후 spark 복수 심볼(`KRW=X,EURKRW=X,JPYKRW=X,CNYKRW=X`, JPY ×100 보정) → 3차 `floatrates.com/daily/usd.json`(USD 단독·`stale=true`). `stale`은 `asOf`가 60분 넘게 지연될 때 `true`.
- **관측성(2026-12-29)**: 업스트림 실패·응답 구조 변경을 조용히 삼키지 않고 Supabase Edge Logs에 구조화 JSON `console.error`로 남긴다 — `{ event: "live_fx_upstream_error", provider, reason, detail, httpStatus, durationMs, ts }` (`reason`: `HTTP_ERROR`·`TIMEOUT`·`INVALID_JSON`·`SCHEMA_CHANGED`·`NETWORK_ERROR`; Authorization/JWT/쿠키/요청 헤더는 기록하지 않음). 네이버는 성공했지만 야후 당일 고/저만 실패·누락된 부분 성공도 경고로 로그·기록한다. 200 응답에 하위 호환 진단 필드 `fallbackUsed`(네이버가 아니면 true)·`warnings`(문제 있을 때만 `[{provider, reason}]`)를 더하고, 502 `UPSTREAM_UNAVAILABLE`에는 `tried`와 함께 `errors[{provider, reason, detail}]`를 담는다. 브라우저는 `fallbackUsed`가 true이거나 `warnings`가 있으면 배지 표시는 깨끗하게 두고 `#liveFxLive`의 `title` 툴팁에만 짧은 이유(예: `네이버 수집 실패(SCHEMA_CHANGED) → 야후 파이낸스 대체 중`)를 표시한다(`liveFxDiagnosticTitle`).
- 브라우저 상태: `localStorage` 키 `finDash.liveFx.selectedCodes.v1`(디폴트 `["FX_USDKRW"]`, 최소 1개 유지)과 `finDash.liveFx.usdRange.v1`(KST `YYYY-MM-DD` 키, 자정 리셋). USD 당일 범위는 서버 야후 `usdDayRange`와 로컬 범위를 merge하고 현재 USD가가 범위 밖이면 low/high를 보강한다.
- **장중 참고 점수(2026-12-29)** — `49-live-fx.js`의 `liveFxRefInputs`·`liveFxScoreAAt`·`liveFxRefModel`·`renderLiveFxRef`: 확정 v5 점수(`primary_score` → `v5_candidate` 의 `total`, 대시보드 확정 점수와 같은 원천) 중 **A축 25점만** 현재 장중 USD/KRW로 다시 계산한 참고 추정치를 실시간 환율 바로 옆(`#lfxRef`: `참고` + `#lfxRefScore` + `#lfxRefDelta`)에 표시한다. `A = Σ w_i × clamp((8 − dev_i)/16, 0, 1)`, `dev_i = (rate / ma_i − 1) × 100`, `w = {1M:3, 3M:4, 6M:5, 1Y:5, 2Y:4, 3Y:4}`로 fx-monitor-v4 `v5_scoring.score_a`와 같은 식이며, `ma_i`는 확정 스냅샷의 A항목 `categories[A].detail[].average`(없으면 `evaluation.period_averages` + 기본 가중치). `delta = A_live − A_confirmed`(확정 평가 환율 `categories[A].evaluation_rate` → `detail[].evaluation_rate` → `evaluation.evaluation_rate`, 없으면 저장된 A 점수로 폴백), `liveScore = clamp(확정 v5 점수 + delta, 0, 100)` — 장중 환율이 확정 평가 환율과 같으면 `delta === 0`·`liveScore === confirmedTotal`이다. B~E 75점은 확정값 고정이며 확정 점수·등급·차트·MD는 읽기만 한다. `renderLiveFx()`(최초 호출·120초 자동 폴링·수동 새로고침)와 `renderLiveFxConfirmed()`(v5 로드 완료)가 매번 다시 그리고 점수·증감은 `digit roll`(상승 `--v5-good`·하락 `--v5-bad`·`0.00p` 중립, 증감은 `+1.22p`/`-1.12p`/`0.00p` 2자리), 안내 문구 `참고 추정 점수 — A축 25점 실시간 · B~E 75점은 오전 확정 고정`(`#lfxRefNote`)과 `title` 툴팁(확정 평가 환율 기준 A·Δ 포함)을 붙인다. A축 기간 평균이 없거나 v5 스냅샷이 없거나 장중 환율이 없으면 `—`와 사유 툴팁(`data-state="na|waiting"`)으로 안전 폴백(NaN 없음), 메인 배지가 USD/KRW가 아니면 숨김(`hidden`). 확정 데이터·DB 스키마·Edge Function 무변경.
- **배포 상태**: 저장소에는 소스만 있고 Supabase Edge Function 배포는 수동 단계다(이 변경에서 배포·실호출 검증을 하지 않았다. `verify_jwt = true`는 배포 시 ON 유지).

- **확정 기준일 자동 선택(VAL-003, `32-load-v5.js`)**: DB 스키마 변경 없이 `evaluation_snapshots` 최근 12행에서
  ① 같은 `evaluation_date` 중복은 최신 `created_at` 1행만 남기고, ② `payload_json.validation_inputs.percentile_basis_date`가
  `row.evaluation_date`와 정확히 같은 행만 확정(`v5IsConfirmedRow`)으로 보고, ③ 가장 최근 확정 행을 메인
  (`v5.meta`·`v5.snapshot`·`v5.payload`)으로, 그보다 이전 날짜의 확정 행을 Δ 비교(`v5.prevMeta`·`v5.prevSnapshot`·`v5.prevPayload`)로 고른다.
  ④ 확정 행보다 더 최신인 시차/잠정 행(예: 평가일 `2026-12-23` · 백분위 기준일 `2026-12-22`)은 `v5.skippedProvisional`
  (`{ snapshot_id, evaluation_date, percentile_basis_date, percentile_metric, created_at }`)에 기록하고 표시에서 건너뛴다.
  ⑤ 확정 행이 하나도 없으면 기존처럼 최신 행으로 폴백하고 `v5.selectionMode='fallback'`으로 잠정 표시한다(확정 선택 시 `'confirmed'`).

## 6. 화면 구성

상단 탭 바(`#tabbar`, `role="tablist"`, `aria-selected`·`aria-controls`, 화살표 키 이동)로 **탭 1 환전 판단(`fx`)** 과 **탭 2 거시 환경(`macro`)** 을 전환한다(선언형 `TABS` 레지스트리, `sections/js/47-tabs.js`). 공통 영역은 위에서 아래로 헤더 → 오늘의 상태 배너 → 상단 고정 요약 바(`#summaryBar`) + 탭 바(`#stickyTop` sticky) → 탭 보조 행(`#tabAux`: 기준일 메타 + 독립 MD 복사 버튼) → 활성 탭 패널 → v5 데이터 품질 바 → 각주 순이다.

- **UX v3 (2026-12-25, “결론 먼저, 근거는 접어서, 신선도는 항상 보이게”)** — `sections/html/34-hero.html`·`sections/styles/34-hero.css`·`sections/js/48-hero.js`:
  - **상단 고정 요약 바(`#summaryBar`)**: `#stickyTop` 안에서 탭 바와 함께 sticky. USD/KRW 환율(원)·v5 점수(소수 둘째 자리 `XX.XX점`) 2개만 모바일(≤620px)에 고정하고 변화율·등급·기준일(`.sb-extra`)은 데스크톱에만 표시한다. 상단 바 점수는 본문 Hero 점수와 같은 반올림 자릿수를 쓴다(v5 미연동 시 v4 점수로 폴백하고 라벨은 `v4`로 바뀐다).
  - **지금 판단 Hero(`#heroCard`)**: 결론 한 줄(`분할 환전 {행동} · {등급} 국면`)과 1차 목표까지 남은 원, 큰 점수·등급 배지·Δ 칩(전일 확정일 대비 `▲ 1.44p · 유리` / `▼ 1.37p · 매수 매력↓`), **점수 게이지(`#heroGauge`)** — 경계 숫자 `0·30·45·60·75·100` 전부 유지, 현재 구간(예 `60·75`와 `중립 (60~75)`)만 강조하고 나머지는 작고 연하게(`is-dim`). **근거는 기본 접힘**(`#heroEvidence[hidden]`, `#heroEvidenceToggle` = `▶ 근거 수치 보기` ↔ `▼ 근거 접기`, 최소 44px)이고 펼치면 A~E 득점 막대·1Y 평균 대비·10Y/1Y 백분위·v4 참고를 보여 준다.
  - **2×2 한눈에 보기 카드(`#glanceGrid`)**: `USD/KRW (일별)` · `1Y 평균 대비` · `한국 REER (월간)` · `금·은 비율 10Y`. 카드마다 기준일·신선도 배지(`.fresh-badge`: `● 정상` / `○ 대기(N/E)` / `! stale`, 기호+텍스트 병기 — 색상 단독 금지)가 붙는다. **Δ 칩(`.delta-chip`)** 은 화살표(숫자 등락 방향)와 색·라벨(달러 매수 기준 유리함: `유리`/`불리`/`중립`/`매수 매력↓`)을 분리하고 화살표와 `+/-` 부호를 함께 쓰지 않는다. `1Y 평균 대비`는 큰 값의 부호(`-6.64%`)와 겹치지 않게 화살표 없는 판정 칩 `평균 하회 · 유리`를 쓴다(방향·유리함 라벨만 있는 보조 정보 칩은 `.info-chip`). **대기(N/E) 상태**에서는 빈 공간 대신 마지막 성공값 + 굵은 `이전값` 배지(`.prev-badge`) + `마지막 성공 · MM-DD` 기준일 칩 + 대기 사유(`지연 N일`·`10Y 백분위 미생성`)를 함께 표시한다.
  - **신선도 배지**: Hero·글랜스 4카드·KPI 5카드 모두에 기준일과 상태 배지가 붙는다(일별 `MM-DD`, 월간 `YYYY-MM`, STALE 기준 일 5일·주 14일·월 65일).
  - **MD 복사 버튼 분리 + 토스트**: 탭 바 바깥 보조 행(`#tabAux`) 우측의 독립 버튼 `현재 탭 MD 복사 ▼`(`#tabCopyBtn` + `#tabCopyMenuBtn`/`#tabCopyMenu`) — 본문 클릭은 현재 탭 MD 복사, ▼는 `현재 탭 MD 복사`/`전체 MD 복사` 드롭다운. 복사 성공 시 하단 토스트(`#copyToast`, `role=status`)를 띄운다. 기존 헤더 `📋 MD 복사`(전체 MD)·▾ 메뉴는 그대로 유지한다.
  - **차트 개선**: 기간 선택을 `localStorage` 키 `fx_dash_ranges`(패널별)에 보존·복원, 차트 기준선 직접 표기(`baselineLabelPlugin`: `_baseline` 데이터셋의 `1년 평균`·`1차 매수 목표` 라벨을 선 위에 그림), **툴팁 위쪽 고정**(v4 Chart.js `position: 'topAnchor'` 포지셔너 — 차트영역 상단 `yAlign:'top'`, v5 SVG `.v5-cx-tip` `top:2px` 고정)으로 현재값 배지·X/Y 알약과 겹치지 않게 함, 로딩 스켈레톤(`.chart-skeleton`·`.chart-box.is-loading`, `.kpi-grid:empty`)으로 레이아웃 점프 방지. 터치 영역 44px↑·`tabular-nums`·단위 병기(원/%, p, 점) 유지, 자동 새로고침 없음.
- **칸소(Kanso · 簡素) UI + A안 Liquid Glass Pill Bulge 탭 바 (2026-12-28)** — `sections/styles/10-tokens.css`·`sections/styles/35-tabs.css`·`sections/html/31-tabbar.html`·`sections/js/47-tabs.js`: 라이트 토큰을 따뜻한 여백·종이 톤(`--bg: #f5f4ef`·`--panel: #fcfbf8`·`--panel-2: #f0eee7`·`--text: #1f2124`·`--muted: #6e6b63`·`--line: #dfdcd2`·`--chip: #eeece5`·`--accent: #2d4a5e`·절제된 `--shadow`)과 보조 색(양호 `#2f6f5e`·주의/상승 `#9c4b3b`·하락 `#3a627d`)으로, 다크 토큰을 차가운 네이비 대신 따뜻한 차콜/묵색(`--bg: #141618`·`--panel: #1b1e21`·`--panel-2: #23262a`·`--text: #eceae4`·`--muted: #9a9890`·`--line: #2d3136`·`--accent: #86a9bf`)으로 통일하고 `theme-color` 메타(라이트 `#f5f4ef`·다크 `#141618`)도 맞췄다. `#dashTabbar` 안에는 활성 탭 뒤에서 흐르는 유리 알약 `.tab-liquid-pill`(`aria-hidden="true"`, `position: absolute`, `z-index: 0`)을 두고 `.tab-btn`은 `z-index: 1`·`background: transparent`·`border-color: transparent`로 바꿨다. 정지 상태는 상단 유리 반사광(`::before`)·하단 슬레이트 포인트(`::after`)·1px 볼록감의 알약이고, `moveLiquidPill(bar, activeBtn, animate)`가 `offsetLeft`/`offsetWidth`로 `transform: translate3d(x, 0, 0)`와 `width`를 갱신하며 이동 시 `is-moving`(가로 stretch + 세로 얇아짐 `@keyframes tabLiquidStretch`, 스프링 `cubic-bezier(0.34, 1.56, 0.64, 1)` 볼록 탄성)을 적용한다. 2탭 50:50 그리드와 3탭 이상 `.is-scroll` 가로 스크롤 모두에서 동작하고 `renderTabbar`·`activateTab`·`resize`·`scroll`·`orientationchange`·`document.fonts.ready`·`ResizeObserver`가 `updateTabLiquidPill`로 위치를 동기화하며 `prefers-reduced-motion: reduce`에서는 애니메이션 없이 즉시 이동한다. 기존 기능·데이터·차트 로직·접근성 속성(`role=tablist`·`role=tab`·`aria-selected`)은 그대로다.
- **장중 참고 환율 배지·커맨드 팔레트·USD 당일 범위·digit roll(2026-12-29)** — `sections/html/36-live-fx.html`·`sections/styles/47-live-fx.css`·`sections/js/49-live-fx.js`: 탭 1 맨 위에 `#liveFxStrip`(응답에 `fallbackUsed`/`warnings` 진단이 있으면 표시는 평소처럼 깨끗하게 두고 `title` 툴팁에만 짧은 이유를 적는다)(확정 기준일·환율·v5 점수·1차 목표를 읽기 전용으로 보여 주는 `#liveFxConfirmed` | `#liveFxLive` 장중 참고 현재가+전일 대비+`#lfxStatus`+`#lfxChips` | `#lfxRange` USD 당일 범위 바 `저/현재 마커/고`)을 둔다. 디폴트 선택 통화는 `FX_USDKRW` 단독이며 `통화 선택 ⌘K` 버튼·`⌘K`/`Ctrl+K`(환율 탭 활성·입력 필드 밖)로 **모달 오버레이** 커맨드 팔레트(`#liveFxPalette`, `hidden` 시 `display: none !important`로 0px — 상시 공간 점유 없음)를 연다. 검색은 코드·심볼·한글 별칭(예: `엔`→JPY)으로 실시간 필터하고 그룹은 ① 선택됨(노출 중·디폴트 USD) ② 주요 통화·지수(`majorList` + `.DXY`) ③ 기타 통화(`normalList`), `↑↓` 이동·`Enter`/클릭 토글(마지막 1개는 해제 불가)·`Esc`/배경 클릭 닫기, 선택은 `localStorage` `finDash.liveFx.selectedCodes.v1`, 2개 이상이면 얇은 칩 행 표시(추가 API 호출 0회). 현재가는 변동 자릿수만 세로 릴(0~9×3행)로 구르는 `digit roll`(상승 위/하락 아래, `420ms cubic-bezier(0.22, 1, 0.36, 1)`, `tabular-nums`, 상승 `--up`/하락 `--down` 틴트 페이드, `prefers-reduced-motion: reduce` 즉시 교체)이고 쉼표·점·변동 없는 자릿수는 고정이다. USD 당일 범위는 야후 베이스 + `localStorage` `finDash.liveFx.usdRange.v1` 병합 + 현재가 돌파 보강(KST 자정 리셋)이며 마커는 `(현재-저)/(고-저)` 위치(라벨은 8~92% 클램프). 모바일 ≤760px에서는 3열이 1열 스택으로 바뀌고 버튼이 44px가 된다. 실시간 USD/KRW 환율 바로 옆에는 확정 v5 점수 중 A축 25점만 장중 환율로 재계산한 **장중 참고 점수**(`#lfxRef` · `#lfxRefScore` · `#lfxRefDelta`, 증감 `+1.22p`/`-1.12p`/`0.00p`)와 안내 문구 `#lfxRefNote`가 붙는다(§5.2, 확정 점수·등급·차트·MD는 바뀌지 않는다). 확정 `fx-monitor` 데이터·점수·차트·MD는 수정하지 않는다.
- **탭 1(환전 판단)**: 장중 참고 환율 스트립(`#liveFxStrip`, 확정 데이터와 분리) → 오늘의 판단 4문 4답 → v5 상단 비교 → KPI 3장(환율·달러 확보 매력도·국내 금) → 패널 1 환율 → 매력도 점수(`#chartScore`, 패널 2b) → 패널 3·4 금·은 → 하단 거시 요약 배지(`#macroSummary`, 4종 배지 + 탭 2 이동 링크).
- **탭 2(거시 환경)**: 거시 환경 6문 6답(`#sixqCard`) → KPI 2장(VIX·수급 · 한·미 M2) → 패널 2 거시 심리와 수급 → 투자자 레버리지 패널(`#panelLeverage`) → 패널 5 한·미 M2 → 실질금리·신용 섹션(패널 6·7) → v5 통합 인사이트(`MACRO-01~10`) → v5 거시 패널 6종.
- 라우팅·초기화: `#tab=fx|macro` 해시(새로고침·직접 진입 유지, 미등록 ID는 `fx` 폴백), `#chartScore`·`#chartM2` 같은 기존 섹션 앵커로 진입하면 해당 탭 자동 활성화 후 스크롤, 비활성 탭은 첫 활성화 때 1회 지연 초기화(`onActivate`)하고 재전환 시 차트 리사이즈(`onResize`), 활성 탭은 `localStorage` 키 `fx_dash_active_tab`에 저장한다. 모바일 390px 탭 바는 50:50 sticky·가로 스크롤 0px, 탭이 3개 이상(`visible >= 3`)이면 탭 바 내부만 `overflow-x: auto; white-space: nowrap`이다. 기존 섹션·패널·차트 삭제는 0건이다.

- 로그인 화면(등대 SVG 엠블럼) → 앱 셸.
- 상단: 제목·기준일·사용자(이메일 · 읽기 전용)·📋 MD 복사·새로고침·테마 전환·`ⓘ`(데이터 동기화 정보, 로그아웃 바로 왼쪽)·로그아웃.
- v5 상단(`#v5Top`): 평가 환율(확정 `validated`) vs 최신 환율(장중 잠정 포함) 기준일 분리, **v5 운영 기본 점수 vs v4 비교**
  좌측(강조) `v5 기본 점수` + 파란 배지 `운영 기본 · CRITERIA_V5`, 우측(중립) `v4 비교` + 회색 배지 `비교·참고 · CRITERIA_V4`
  (fixture 예시 `70.64점·100%` vs `68.57점·98%`), A~E·D1~D5 비교 행, `D 항목 D1~D5 (10년 창 백분위 P)` 캡션,
  `Δ = v5 − v4(+부호)`와 "v5가 운영 기본 점수이며 v4는 비교·참고용으로 유지합니다." 안내, 미연동 안내(`#v5NotLinked`).
  스냅샷 payload는 신규 `primary_score`(v5) 우선·이전 `v5_candidate`(v5) 순으로 읽고 v4는 `score` 블록(없으면 reports)을 쓴다.
- 오늘의 상태 배너 1개, KPI 카드 5개(탭 1 `#kpiGrid` 3장 + 탭 2 `#kpiGridMacro` 2장), M2 3종 표기(한·미·Gap), 실질금리·신용·단기자금 카드 3개.
  배너 기준일 영역(`#bannerDate`)은 확정 선택 시 `확정 기준일 YYYY-MM-DD` + 초록 배지 `VAL-003 일치 (확정)`(`#bannerValBadge`),
  폴백 시 `기준일 YYYY-MM-DD` + 주황 배지 `VAL-003 미일치 (잠정)`, v5 스냅샷이 없으면 기존 v4 보고서 기준일이다.
  건너뛴 잠정 행이 있으면 데스크톱은 인라인 `ⓘ YYYY-MM-DD 잠정(백분위 MM/DD 대기) 자동 건너뜀`(`#bannerSkip`),
  모바일(≤620px)은 줄바꿈 없는 짧은 배지 `확정일 MM/DD`(`#bannerDateShort`)와 `ⓘ` 버튼(`#bannerSkipBtn`, `title` 툴팁 + 클릭 시 `#bannerSkip` 펼침)으로 표시한다.
- **오늘의 판단 4문 4답 카드(`#fourqCard`, `sections/html/32-fourq.html`·`sections/js/45-fourq.js`·`sections/styles/45-fourq.css`)**: 배너 바로 아래, 기본 상태는 **접힘**(제목 + `Q1 {등급} {v5점수}`·`Q2 어제보다 {Δ}`·`Q3 {최고요인}% · {최저요인}%`·`Q4 하방 압력 {N}건` 요약 칩 4개 + `펼치기 ▼`, `aria-expanded="false"`, `#fourqBody[hidden]`). 토글은 `data-state="collapsed|expanded"`를 바꾸고 사용자가 펼친 기록은 `localStorage` 키 `fx_dash_4q_expanded === '1'`로만 복원한다(기록이 없으면 접힘). 펼치면 2×2 그리드(Q1 등급·행동·v5 점수·0~100 막대와 70점 기준선·1Y 평균 괴리·환율 10Y/1Y 백분위·v4 참고 / Q2 전일 대비 Δ점수·판정 라벨·A~E 요인별 변화 상위 3개 / Q3 A~E 득점·배점 막대 / Q4 경상수지·수출 백분위·1Y 최저 여력·MACRO 경보·외국인 63일 수급 + 반등 조건 C1~C4)와 `?` 도움말 4곳(`4q-q1`~`4q-q4`). `32-load-v5.js`가 `evaluation_snapshots`를 `limit(12)`로 읽어 확정 기준일 자동 선택(VAL-003) 결과를 `v5.meta`·`v5.prevMeta`·`v5.prevPayload`·`v5.skippedProvisional`에 담는다(확정 행 1개뿐이면 비교 불가 → `비교 스냅샷 1건뿐`). 4문 4답 헤더에는 `확정 기준일 YYYY-MM-DD`와 초록 배지 `VAL-003 일치 (확정)`(`#fourqConfBadge`, 펼침 데스크톱에서 표시), Q2에는 `확정일 간 비교 — 평가일·백분위 모두 YYYY-MM-DD 일치 (VAL-003)` 안내가 붙는다(예: `2026-12-21 63.38 → 2026-12-22 64.82 = +1.44`). `loadV5()` 완료 뒤 `renderFourQ()`로 다시 그린다. `50-banner.js`의 한 줄 문구는 v5 스냅샷이 있으면 `현재는 {등급} 국면입니다 — v5 XX.XX점 (어제보다 ±X.XX점 · 환율 X,XXX.XX원)`로 통일하고, `91-markdown.js`는 MD 최상단에 `## 오늘의 판단 4문 4답` 블록을 붙인다(v5 미연동 시 생략). 모바일 390px: 접힘 시 요약 칩 `repeat(2, minmax(0, 1fr))` 2×2, 펼침 시 1열 스택, `overflow-x: hidden`·`min-width: 0`으로 가로 스크롤 0px.
  v5 스냅샷이 있으면 배너의 `FX 매력도 (환전 유리도)` 주 칩이 v5 기본 점수(`64.8점 · 중립 (v5 기본)` 형식, 강조 테두리)이고
  `v4 참고` 칩을 병기하며, 대표 KPI는 v5 점수(소수 2자리)와 `중립 · v5 기본 (100%) | v4 참고 62.6 (98%)` 보조줄을 보여 준다.
  `loadV5()` 완료 뒤 `renderV5()`에 이어 `renderBanner()`·`renderKpis()`를 다시 호출해 v5 점수로 갱신하고, v5 스냅샷이 없으면 v4로 폴백한다.
- **거시 환경 6문 6답 카드(`#sixqCard`, `sections/html/42-sixq.html`·`sections/js/46-sixq.js`·`sections/styles/46-sixq.css`)**: 탭 2 첫 화면, 기본 상태는 접힘(`localStorage` 키 `fx_dash_6q_expanded === '1'`일 때만 펼침 복원). Q1~Q6을 임계값 규칙으로 동적 판정하고(목업 수치 하드코딩 없음), 확정일 2개로 Δ 비교, ISM PMI는 `NOT_EVALUABLE`(부분 판단), STALE 기준은 일 5일·주 14일·월 65일, 데이터 없음·조회 실패·v5 미연동 안내를 표시한다. `?` 도움말 6곳(`6q-q1`~`6q-q6`), MD 복사에 `## 거시 환경 6문 6답` 절.
- **투자자 레버리지 패널(`#panelLeverage`, `sections/html/56-leverage-panel.html`·`sections/js/33-load-leverage.js`·`sections/js/44-leverage.js`·`sections/styles/71-leverage.css`)**: FINRA Margin Debt(`US_MARGIN_DEBT`)·FRED NFCILEVERAGE(`US_NFCI_LEVERAGE`)와 지수 2종(`US_SP500`·`US_NASDAQ`)을 `observations`에서 읽어 JS 파생 4종(Margin Debt YoY · 고점 대비 DD · ÷S&P 500 · ÷NASDAQ, 월말 종가 기준)을 계산한다(fx-monitor PR #45 규칙과 동일, DDL 0건). MD 절 `## 11. 투자자 레버리지 (FINRA Margin Debt · FRED NFCILEVERAGE)`.
  패널 안에 **레버리지 통합 비교 차트(`#chartLeverage`, `44-leverage.js` `levCompareModel`·`buildLeverageChart`)**가 있다: `US_MARGIN_DEBT`(월간) · `US_SP500` · `US_NASDAQ`(NASDAQ-100이 아닌 **NASDAQ 종합지수 `NASDAQCOM`**)을 월말 종가 기준 공통 월 교집합으로 정렬한다(보간·대체 없음). 기간 버튼 `[data-panel="lev"]` 1Y·3Y·5Y(기본)·10Y·전체(마지막 달 포함 양끝), 정규화 버튼 `[data-panel="levMode"]` Z-score(기본: 선택 기간 평균 0·표준편차 1, ±1σ 음영·0 점선·±2σ 참고선 플러그인 `levSigmaBandPlugin` 등록)·Min-Max(0~100)·지수=100(첫 달=100). 선택 기간 Pearson `r(MD, S&P 500)`·`r(MD, NASDAQ 종합)`을 `#levCorr`에 표시하고(표본 부족·분산 0은 —), 툴팁은 정규화 값+원시 값(`$1.36T`·`7,345`·`24,479`)을 함께 보여 준다. 차트 UX는 공용 `baseOptions`·`crosshairPlugin`을 그대로 재사용하며, σ=0·표본 부족·공통 월 없음은 빈 캔버스 대신 `chart-empty` 안내(NOT_EVALUABLE)를 표시한다. 탭 2 `onActivate`에서 1회 생성, 재전환은 `onResize`의 `resizeChartsOf`에 포함되며, 탭 2 MD(`leverageMarkdownLines`)에도 Z-score 최신값·r 한 줄을 DOM 없이 생성한다.
- 차트 캔버스 9개: `chartFx`, `chartMacro`, `chartScore`, `chartGold`, `chartEtf`, `chartM2`, `chartReal`, `chartCredit`, `chartLeverage`
  (패널 1~7 + 점수 서브차트 + 레버리지 통합 비교). 비활성 탭 차트는 지연 초기화된다(첫 화면 탭 1 차트 4개, 탭 2 활성화 후 합계 9개). v5 패널 차트는 캔버스를 쓰지 않고 SVG(`#v5…Chart svg`)로 그린다(레버리지 통합 비교 차트를 더해 캔버스 9개 계약).
- 차트 공통 UX(`sections/js/70-charts-base.js` `crosshairPlugin`, `sections/js/88-v5-render.js` `svgLineChart`, `sections/styles/75-v5.css`):
  호버·터치 시 십자(+) 크로스헤어(세로·가로 점선)·활성 점·툴팁, X축 날짜 알약·Y축 값 알약(차트 단위·scale 표기, M2는 `YYYY-MM`),
  우측 끝 최신값 상시 배지(첫 번째 보이는 계열의 마지막 값, v4는 `layout.padding` 오른쪽에 폭 확보), 범례 클릭 토글
  (숨김은 흐림+취소선, 포인터 커서, 마지막 계열 보호, v5는 보이는 계열로 Y축 재스케일). v4는 Chart.js 플러그인 훅
  (`beforeInit`·`beforeDatasetsDraw`·`afterDatasetsDraw`)으로 캔버스에, v5는 SVG 위 HTML 오버레이(`.v5-cx-*`)로 그리며
  라이트·다크 테마 토큰(`--tooltip-bg`, `--tooltip-text`, `--c-crosshair`)을 따른다. 점수 배점 가로 막대(`chartScore`)는
  범례 없음·최신값 배지 없이 십자 크로스헤어와 축 라벨만 표시한다.
- 패널: 1 원·달러 환율·이동평균 / 2 거시 심리·5요인 배점 / 3 국내 금·김치 프리미엄 / 4 금·은·IAU·SLV /
  5 한·미 M2 / 6 실질금리·기대인플레 / 7 미국 신용.
- v5 통합 인사이트(`#v5Insights`): `MACRO-01~10` 카드 — 상태(`TRIGGERED`/`NOT_TRIGGERED`/`NOT_EVALUABLE`),
  `ISM PMI 미확보` 명시, 근거·관측일·한계·포괄률.
- v5 거시 패널 6종(`#v5Macro`): ① 신용 OAS 3년 백분위 ② 순유동성(수요일 시점 일치+4주 기여도)
  ③ 실물 Sahm·실업수당·PMI 불가 ④ 한국 경상수지/GDP·반도체 기여도·단기외채 ⑤ 글로벌 통화 아시아 바스켓(CNY 대체)·원화 상대강도
  ⑥ 금은비 10Y·20Y 일별 이력부족 분리.
- v5 데이터 품질·스냅샷 ID 바(`#v5QualityBar`): VALID/NOT_EVALUABLE 집계, 파생 미생성 사유, 평가 기준일, 확정일 선택(확정 VAL-003 일치 · 건너뛴 잠정 행), 스냅샷 UUID.
- 도움말(`?`): 주요 KPI 카드 5 · 차트 패널 9(패널 1~7 + 매력도 점수 + 레버리지) · 실질금리·신용 카드 3 · v5 영역 10 · 4문 4답 카드 4 · 6문 6답 카드 6 · 거시 요약 1 = 38개 버튼. 클릭하면 설명 박스
  (지표 설명·해석 기준·출처·한계)가 열리고 다시 클릭하면 닫힌다(`aria-expanded`, `aria-controls`, `.help-box[hidden]`).
- 보조 기능: 라이트·다크 테마(`localStorage` 키 `fin-dashboard-theme`, 첫 페인트 전 인라인 스크립트로 적용),
  화면 내용을 마크다운으로 복사(이중 모드: 헤더 `📋 MD 복사` 메인 버튼은 전체 MD, ▾ 드롭다운에 `현재 탭 MD 복사`·`전체 MD 복사`, 클립보드 거부 시 `<textarea>` 폴백; 요약·KPI·`## 10. v5 거시지표·통합 인사이트`에 `v5 기본 점수` → `v4 비교·참고` 순서, v5 스냅샷 생성 시각 포함; 전체 MD는 공통 메타 헤더와 `## [1] 환전 판단` / `## [2] 거시 환경` 구분 헤더로 두 탭을 합치고 미방문 지연 탭도 포함), 반응형(모바일 390×844 검증 장면 존재).
- 데이터 동기화 정보(`#syncInfoBtn` → `#syncInfoPopover`): DB 스키마 변경 없이 기존 조회 컬럼만 재사용한다 —
  상태 배지(`정상 최신` / `일부 누락` / `v5 미연동` / `v5 일부 누락`), v4 보고서 생성 시각(`reports.generated_at`),
  v5 스냅샷 생성 시각(`evaluation_snapshots.created_at`), 확정일 선택(확정 기준일 · VAL-003 일치 · 건너뛴 잠정 행),
  대시보드 조회 시각(`state.loadedAt`, `loadAll()` 완료 시점)을 KST(`YYYY-MM-DD HH:MM KST`)로 표시하고,
  평가 기준일이 전일(또는 직전 영업일)인 이유와 확정 스냅샷 자동 선택·잠정 건너뜀을 안내한다.
  클릭 토글, 바깥 클릭·`Escape` 닫힘, 390px·다크 모드 대응(`.sync-info-popover`, `sections/js/93-sync-info.js`).

## 7. 빌드 파이프라인(저장소 밖)

`fin-dashboard.html`은 저장소 밖 `fx-dashboard-build/`에서 조립한다.

```
fx-dashboard-build/
  sections/           85개 섹션(manifest.json 순서대로 이어 붙임)
    00-doc-head.html  문서 머리말·메타·테마 선적용
    01~02 styles...   <style> 열고 닫기 + styles/*.css(10-tokens.css: 칸소 라이트/다크 토큰, 35-tabs.css: 상단 고정 요약 바·탭 바·A안 Liquid Glass Pill Bulge 탭 인디케이터·탭 보조 행·거시 요약 배지, 34-hero.css: UX v3 Hero·게이지·글랜스 카드·신선도 배지·Δ 칩, 45-fourq.css: 4문 4답 카드, 46-sixq.css: 6문 6답 카드, 47-live-fx.css: 장중 참고 환율 배지·커맨드 팔레트·digit roll, 71-leverage.css: 레버리지 패널, 75-v5.css: 도움말·v5 영역)
    html/             로그인·앱 셸·헤더·상태 바·배너·요약 바+탭 바+보조 행(31-tabbar)·탭 1(33-tab-fx-open: 장중 참고 환율·팔레트 모달 36-live-fx·Hero·글랜스 34-hero·4문 4답 32-fourq·v5 상단 비교·KPI·패널 1·매력도 점수·금·은·거시 요약 62-macro-summary)·탭 2(64-tab-fx-close-macro-open: 6문 6답 42-sixq·KPI 2장 43-kpi-macro·패널 2 거시 심리 55-panel-macro·레버리지 56-leverage-panel·M2·실질금리·신용·v5 인사이트·v5 거시 패널 6종)·탭 패널 종료(88-tab-panels-close)·v5 품질 바·각주
    03~04 scripts... <script> 열고 닫기 + js/*.js(05-help.js, 32-load-v5.js, 33-load-leverage.js, 44-leverage.js, 45-fourq.js, 46-sixq.js, 47-tabs.js, 48-hero.js, 49-live-fx.js, 88-v5-render.js, 93-sync-info.js)
  build.py            섹션 조립 + 자리표시자(URL·키) 치환 + 안전 점검 → fin-dashboard.html
  check_syntax.py     인라인 스크립트 구문 검사
  dashboard-contract.json  유지해야 할 요소·동작 57개 항목(정적 638건 + 실행 300건 = 938건 · v5 운영 기본 점수 전환·4문 4답 카드·확정일 자동 선택(VAL-003)·2탭 분리(tabs.registry·lazy-activate·section-preservation·markdown-copy)·6문 6답·레버리지(leverage.panel·leverage.compare-chart)·거시 요약 배지·UX v3(ux-v3.summary-hero·fresh-delta·evidence-copy-toast·charts-loading)·칸소 UI·A안 Liquid 탭 바(kanso.liquid-tabbar)·장중 참고 환율·참고 점수·팔레트·digit roll(live-fx.badge-palette) 계약 포함)
  verify_dashboard.py 계약 검증(정적 626건 + headless Chromium 실행 300건, 장면 7개)
  tests/              모의 데이터(v5 스냅샷·테이블 추출 포함)·Supabase 스텁·Chart.js 벤더·jsdom 대체 테스트 10종(leverage_compare_jsdom_test.js·twotab_jsdom_test.js·ux_v3_jsdom_test.js·kanso_liquid_tabbar_jsdom_test.js·live_fx_jsdom_test.js 포함, 외부 네트워크 없이 검증)
  dist/               로컬 검증용 산출물(가짜 자격증명) — 저장소에 넣지 않는다
```

- v5 모의 데이터는 `tests/fixtures/v5_snapshot_payload.json`(사본 DB 최신 `evaluation_snapshots` payload)과
  `tests/fixtures/v5_tables_extract.json`(insight_results·derived_observations·collection_state·metric_definitions·v5 원천 관측값)을
  `tests/support/make_fixture.py`가 `dashboard-fixture.json`의 `v5` 블록으로 합친 것이다.
- 검증 장면(scene): `login` · `app`(v5 연동) · `app_dark` · `mobile`(390×844) · `mobile_login` ·
  `app_v4only`(v5 테이블 없음 → 미연동 안내·v4 정상 렌더·오류 0) · `app_v5tables`(스냅샷 없이 v5 테이블만 → 테이블 조립 경로).

- 자격증명은 환경변수(`SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`)로만 받아 자리표시자에 치환한다.
- `build.py`는 자리표시자 잔존 0건, 금지 문자열(`sb_secret` · `service_role` · Open API 키 등) 0건을 검사한다.
- 산출물에는 소스 리비전 표시가 없다. 배포본과 빌드 소스의 대응을 자동으로 확인할 방법이 아직 없다(RoadMap `RM-002`).

## 8. 저장소 디렉터리 지도

```
allsteady.github.io/
  fin-dashboard.html            배포본(빌드 산출물)
  README.md                     저장소 안내·훅 설치/사용법
  docs/
    Architecture.md             이 문서
    fin-dashboard_RoadMap.md    계획
    fin-dashboard_Backlog.md    개선 거리
    fin-dashboard_History.md    완료 이력
    ci-docs-check.yml.example   GitHub Actions 예시(아직 켜지 않음)
  schema/
    ddl_supabase.md             페이지가 의존하는 Supabase 읽기 계약
  supabase/functions/live-usdkrw/
    index.ts                    장중 참고 환율 Edge Function 소스(배포는 수동 · Verify JWT ON · CORS https://allsteady.github.io)
  .githooks/
    pre-commit                  스테이징 검사(메시지 불필요 부분)
    commit-msg                  메시지 기반 검사(완료 선언·영향 범위)
  scripts/
    verify_commit_docs.py       검증기(6단계, --check/--ci)
  demo_widget/ tour/ interior/ libs/ javascripts/ stylesheets/ resources/
                                예전 정적 자산(대시보드와 무관, 루트에 함께 배포)
```

## 9. 문서·검증 규칙

문서 3종과 커밋 전 검증 훅의 규칙·설치는 [../README.md](../README.md) 5~10장에 있다. 요점만 옮기면:

- 계획·개선·완료 기록은 `docs/` 세 문서의 표로만 남기고, 표 열 순서는 템플릿으로 고정한다.
- 커밋 메시지의 `Docs-Done` · `Docs-Verify` · `Docs-Impact` 로 완료 선언과 영향 범위를 적는다.
- 영향 범위 `Architecture`를 선언하면 이 파일(`docs/Architecture.md`)의 스테이징 변경이 있어야 통과한다.

## 10. 알려진 한계

- **단일 600KB HTML**: 빌드 소스는 저장소 밖에 있고, 저장소에는 산출물만 있다. 따라서 GitHub에서의 코드 리뷰는
  사실상 불가능하고, 변경 이력은 커밋 메시지와 `docs/fin-dashboard_History.md`로만 남는다.
- **v5 확장 테이블 의존**: evaluation_snapshots·insight_results·derived_observations·collection_state·metric_definitions이
  없으면 v5 영역은 "v5 미연동(RM-011 대기)" 안내만 표시하고 배너·KPI는 v4 보고서 점수로 폴백한다(검증 장면 `app_v4only`·`app_v5tables`).
  2026-12-23 fx-monitor PR #36(`cbda7ae`)으로 v5(`CRITERIA_V5`)가 운영 기본 점수이고 v4(`CRITERIA_V4`)는 비교·참고용으로 유지된다.
  이전 형식 스냅샷(v5_candidate만 있는 경우)도 v5 점수로 해석한다.
- **CI 없음**: `.github/workflows/` 가 없다. 커밋 전 검증은 로컬 훅에 의존하며 `--no-verify` 로 우회할 수 있다.
  `--ci` 모드와 Actions 예시는 준비되어 있으나 켜지 않았다.
- **빌드 재현성**: 산출물에 소스 리비전 표시가 없어, 배포본이 어느 섹션 상태에서 나왔는지 저장소만으로는 알 수 없다.
- **CDN 의존**: 차트·Supabase 클라이언트를 CDN에서 받는다. CDN 장애 시 화면이 뜨지 않는다.
- **예전 자산 공존**: 루트의 jQuery Mobile 예제·여행 페이지가 같은 도메인에 계속 배포된다.
- **장중 참고 환율 미배포·미검증**: `supabase/functions/live-usdkrw/index.ts`는 저장소에 소스만 있고 Supabase Edge Function 배포·실호출(네이버·야후·floatrates 원응답 파싱, `verify_jwt` 401/200)은 수동 단계라 이 변경에서 검증하지 않았다. 브라우저 실렌더(Playwright Chromium 실행 계약 300건·아이폰 390px 실기기)도 Chromium이 없는 환경이라 미실행이며, jsdom 대체 테스트 10종으로 확인했다(2026-12-29 장중 참고 점수·증감 추가 후 1,886/1,886 통과 — `live_fx_jsdom_test.js` 336단언 포함; 실제 390px 레이아웃·페인트는 jsdom 한계로 제외).
