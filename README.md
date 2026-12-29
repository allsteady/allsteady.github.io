# allsteady.github.io

`allsteady`의 GitHub Pages 사용자 사이트 저장소다. 저장소 이름이 곧 도메인(`https://allsteady.github.io/`)이고,
`master` 브랜치의 파일이 그대로 배포된다. 빌드 단계 없이 **정적 HTML**을 서빙한다.

> 이 저장소는 **공개(public)** 다. 비밀값(`sb_secret_*`, `service_role` 키, 수집 API 키, Open API 키 등)을
> 절대 커밋하지 않는다. `fin-dashboard.html`에 들어 있는 `sb_publishable_*`는 Supabase가 공개용으로 발급하는
> publishable 키이며, 접근은 RLS 정책으로 제한한다(`docs/Architecture.md` 3장).

## 1. 무엇이 들어 있나

| 경로 | 내용 |
|---|---|
| `fin-dashboard.html` | **달러 확보 · 금·은 대시보드**(Supabase Auth 로그인 + RLS, Chart.js + v5 거시 SVG 패널). **2탭(탭 1 환전 판단 · 탭 2 거시 환경)** v5 대시보드, 각 KPI·패널 `?` 도움말 토글 포함. 현재 이 저장소의 주 산출물 |
| `index.html` | GitHub Pages 기본 생성 페이지(2013년 생성 그대로) |
| `demo_widget/`, `tour/`, `interior/`, `libs/`, `javascripts/`, `stylesheets/`, `resources/` | jQuery Mobile 예제·여행 페이지 등 예전 정적 자산 |
| `docs/` | 작업 문서: RoadMap · Backlog · History + `Architecture.md` |
| `schema/` | 페이지가 의존하는 Supabase 읽기 계약(`ddl_supabase.md`) |
| `supabase/functions/live-usdkrw/` | 장중 참고 환율 배지·커맨드 팔레트·USD 당일 Min/Max용 Supabase Edge Function 소스(`index.ts`). 업스트림 실패·스키마 변경은 `live_fx_upstream_error` 구조화 JSON 로그(`console.error`, 헤더·토큰 미기록)로 남긴다. **배포는 수동 단계이며 저장소에서 자동 배포하지 않는다** |
| `.githooks/`, `scripts/` | 커밋 전 문서 검증 훅과 검증 스크립트(아래 9장) |

## 2. fin-dashboard 열기

- 주소: <https://allsteady.github.io/fin-dashboard.html>
- 이메일·비밀번호로 Supabase 계정에 로그인해야 데이터가 열린다. 로그인 전에는 수치를 내려받지 않는다.
- 페이지는 `noindex, nofollow` 메타 태그로 검색 노출을 막고 있고, 화면에는 "읽기 전용"으로 표시된다.
- 데이터는 Supabase 테이블 `reports` · `rolling_windows` · `observations` 에서 읽는다(쓰기 없음).
- v5 영역(평가·최신 환율 기준일 분리, v5 운영 기본 점수 vs v4 비교, 통합 인사이트 `MACRO-01~10`, 거시 패널 6종, 데이터 품질·스냅샷 ID 바)은
  v5 확장 테이블(`evaluation_snapshots` · `insight_results` · `derived_observations` · `collection_state` · `metric_definitions`,
  RM-011 적용 후)이 있으면 실데이터를 읽고, 아직 없으면 v5 영역에만 "미연동(RM-011 대기)" 안내를 표시한다.
  기존 v4 화면(배너·KPI 5·차트 1~7·실질금리/신용 섹션)은 v5 테이블 없이도 그대로 렌더링되며 JS 오류는 0건이다.
- 2026-12-23 fx-monitor PR #36으로 운영 기본 점수가 v5(`CRITERIA_V5`)로 전환됐다. v5 스냅샷이 있으면 상단 배너의 `FX 매력도 (환전 유리도)` 주 칩과 대표 KPI가 v5 기본 점수(예: `64.8점 · 중립 (v5 기본)`, KPI `64.82`·`중립 · v5 기본 (100%) | v4 참고 62.6 (98%)`)를 보여 주고 v4(`CRITERIA_V4`)는 참고로 병기한다. v5 상단 비교 카드는 좌측 강조 `v5 기본 점수`(`운영 기본 · CRITERIA_V5`)와 우측 중립 `v4 비교`(`비교·참고 · CRITERIA_V4`)를 나란히 두며, v5 스냅샷이 없으면 배너·KPI는 v4 보고서 점수로 폴백한다(DB 스키마 변경 없음).
- 주요 KPI 카드·차트 패널·v5 패널의 `?` 버튼은 지표 설명·해석 기준·출처/한계 박스를 열고 닫는다(`aria-expanded` 토글).
- **2탭 구조(탭 1 `환전 판단` · 탭 2 `거시 환경`)**: 상단 탭 바(`#tabbar`, `role="tablist"`)에서 두 탭을 전환한다. **탭 1(환전 판단, `fx`)** 에는 오늘의 판단 4문 4답 카드 · v5 운영 기본 점수 비교 · KPI 3장(환율·달러 확보 매력도·국내 금) · 패널 1 환율 · 매력도 점수(`#chartScore`) · 금·은(패널 3·4) · 하단 거시 요약 배지(`#macroSummary`: MACRO 경보 · VIX · 마진 빚 · 레버리지 + 탭 2 이동 링크)가 있고, **탭 2(거시 환경, `macro`)** 에는 **「거시 환경 6문 6답」 카드**(`#sixqCard`, 기본 접힘, `localStorage` 키 `fx_dash_6q_expanded`, ISM PMI `NOT_EVALUABLE`, STALE 기준 일 5일·주 14일·월 65일) · KPI 2장(VIX·수급 · 한·미 M2) · 패널 2 거시 심리와 수급 · **투자자 레버리지 패널**(`#panelLeverage`: FINRA Margin Debt·FRED NFCILEVERAGE 등 원천 4계열에 JS 파생 4종 — Margin Debt YoY · 고점 대비 DD · ÷S&P 500 · ÷NASDAQ)과 **레버리지 통합 비교 차트**(`#chartLeverage`: `US_MARGIN_DEBT` 월간 · `US_SP500` · `US_NASDAQ`(NASDAQ 종합지수 `NASDAQCOM` — NASDAQ-100이 아님)을 월말 종가 기준 공통 월 교집합으로 정렬(보간·대체 없음), 기간 1Y·3Y·5Y(기본)·10Y·전체, 정규화 Z-score(기본, 평균 0·σ=1, ±1σ 음영·0 점선·±2σ 참고선)·Min-Max(0~100)·지수=100, 선택 기간 Pearson `r(MD, S&P 500)`·`r(MD, NASDAQ 종합)` 표시, 범례 토글·십자 크로스헤어·X/Y축 라벨·우측 최신값 배지·정규화+원시 값 툴팁 재사용, 탭 2 첫 활성화 때 지연 초기화·재전환 시 resize) · 패널 5 한·미 M2 · 실질금리·신용 섹션(패널 6·7) · v5 통합 인사이트(`MACRO-01~10`) · v5 거시 패널 6종이 있다. 기존 섹션·패널·차트를 삭제한 것은 0건이다. 탭은 선언형 `TABS` 레지스트리(`sections/js/47-tabs.js`)로 정의하고 `#tab=fx|macro` 해시로 라우팅한다(새로고침·직접 진입 유지, 알 수 없는 ID는 `fx` 폴백, `#chartScore`·`#chartM2` 같은 기존 섹션 앵커로 진입하면 해당 탭을 자동 활성화한 뒤 스크롤). 비활성 탭은 첫 활성화 때 한 번만 지연 초기화하고 다시 전환하면 차트를 리사이즈한다. 키보드 ←/→/Home/End 이동, 활성 탭은 `localStorage` 키 `fx_dash_active_tab`에 저장한다. 모바일 390px 탭 바는 50:50 sticky이고 가로 스크롤은 0px다(탭이 3개 이상이면 탭 바 내부만 가로 스크롤). DB 스키마 변경은 없다.
- **UX v3(2026-12-25 승인 목업 v3, “결론 먼저, 근거는 접어서, 신선도는 항상 보이게”)**: 상단 고정 요약 바(`#summaryBar` — `#stickyTop`에서 탭 바와 함께 sticky, 모바일 390px에서는 USD/KRW 환율과 v5 점수(소수 둘째 자리 `XX.XX점`) 2개만 고정하고 변화율·등급·기준일은 아래 카드로 내림), 탭 1 첫 화면의 **지금 판단 Hero**(`#heroCard`: 결론 한 줄·1차 목표까지 남은 원·큰 점수와 등급·Δ 칩·점수 게이지 `#heroGauge` — 경계 숫자 `0·30·45·60·75·100` 전부 유지하고 현재 구간만 강조 — · 기본 접힘 근거 `▶ 근거 수치 보기`/`▼ 근거 접기` 44px), **2×2 한눈에 보기 카드**(`#glanceGrid`: USD/KRW (일별)·1Y 평균 대비·한국 REER (월간)·금·은 비율 10Y), 카드마다 기준일·신선도 배지(`● 정상`/`○ 대기(N/E)`/`! stale`, 기호+텍스트 병기), **Δ 칩**(화살표=숫자 등락 방향, 색·라벨=달러 매수 기준 유리함 — `▼ 0.34% · 유리`·`▲ 1.44p · 유리`·`▼ 1.37p · 매수 매력↓`, 화살표와 `+/-` 부호 중복 0건, `1Y 평균 대비`는 큰 값 `-6.64%` + 화살표 없는 `평균 하회 · 유리`), 대기(N/E) 카드의 마지막 성공값 + 굵은 `이전값` 배지 + 기준일/대기 사유, 탭 바 바깥 보조 행(`#tabAux`) 우측의 독립 **`현재 탭 MD 복사 ▼`** 버튼과 하단 토스트(`#copyToast`), 차트 기간 선택 `localStorage` 보존(`fx_dash_ranges`)·기준선 직접 표기(`1년 평균`·`1차 매수 목표`)·툴팁 위쪽 고정(v4 `topAnchor`·v5 SVG `top:2px`)·로딩 스켈레톤. 기존 기능(2탭·6문 6답·레버리지 비교 차트·이중 MD 복사·차트 크로스헤어/범례 토글)은 그대로며 DB 스키마 변경은 없다.
- **칸소(Kanso · 簡素) UI 보정 + A안 Liquid Glass Pill Bulge 탭 바(2026-12-28)**: 라이트 테마는 따뜻한 여백 `#f5f4ef`·종이 카드 `#fcfbf8`·보조 표면 `#f0eee7`·먹색 `#1f2124`·들회색 `#6e6b63`·1px 헤어라인 `#dfdcd2`·칩 `#eeece5`·슬레이트 강조 `#2d4a5e`·절제된 그림자(`0 1px 2px rgba(31, 33, 36, .04), 0 6px 18px rgba(31, 33, 36, .05)`)로, 다크 테마는 차가운 네이비 대신 따뜻한 차콜/묵색(`#141618`·`#1b1e21`·`#23262a`·`#eceae4`·`#9a9890`·`#2d3136`·`#86a9bf`)으로 통일하고 보조 색(양호 `#2f6f5e`·주의/상승 `#9c4b3b`·하락 `#3a627d`)과 `theme-color` 메타(`#f5f4ef`/`#141618`)도 맞췄다. 탭 바(`#dashTabbar`)에는 활성 탭 뒤에서 흐르는 유리 알약(`.tab-liquid-pill`, `aria-hidden="true"`)을 두고 버튼(`.tab-btn`)은 `z-index: 1`·투명 배경/테두리로 바꿨다 — 상단 유리 반사광(`::before`)·하단 슬레이트 포인트(`::after`)·1px 볼록감의 정지 상태, 이동 시 `moveLiquidPill()`이 `offsetLeft`/`offsetWidth`로 `transform: translate3d(x, 0, 0)`·`width`를 갱신하며 가로 stretch·세로 얇아짐 keyframe(`is-moving`, `@keyframes tabLiquidStretch`)과 스프링 `cubic-bezier(0.34, 1.56, 0.64, 1)` 볼록 탄성을 적용한다. 2탭 50:50 그리드와 3탭 이상 `.is-scroll` 가로 스크롤 모두에서 동작하고 `renderTabbar`·`activateTab`·`resize`·`scroll`·`orientationchange`·`document.fonts.ready`·`ResizeObserver`가 `updateTabLiquidPill`로 위치를 동기화하며 `prefers-reduced-motion: reduce`에서는 애니메이션 없이 즉시 이동한다. 기존 기능·데이터·차트 로직·접근성 속성은 100% 보존한다.
- **장중 참고 환율 배지 · 커맨드 팔레트(모달) · USD 당일 범위 · digit roll(2026-12-29)**: 탭 1(환전 판단) 맨 위에 확정 `fx-monitor` 값(확정 기준일·환율·v5 점수·1차 목표)과 **나란히 분리된** 장중 참고 스트립(`#liveFxStrip`, `sections/html/36-live-fx.html`·`sections/styles/47-live-fx.css`·`sections/js/49-live-fx.js`)을 둔다. 확정 값은 읽기만 하며 점수·백분위·차트·MD를 덮어쓰지 않는다. 장중 값은 Supabase Edge Function `live-usdkrw` 1회 호출(네이버 일괄 65행→중복 제거 61종 + 야후 `KRW=X` 당일 고/저, 실패 시 야후 복수 심볼→floatrates)로 받아 **로그인 + 환율 탭 활성 + `document.visibilityState === 'visible'`**일 때만 120초 재귀 `setTimeout`으로 자동 폴링하고(탭 전환·숨김 시 일시정지), 수동 `새로고침`은 30초 쿨다운을 둔다. 디폴트 노출 통화는 `FX_USDKRW` 단독이며 `통화 선택 ⌘K` 버튼·`⌘K`/`Ctrl+K`(환율 탭 활성·입력 필드 밖)로 **모달 오버레이 커맨드 팔레트**(`#liveFxPalette`, 닫힘 시 `hidden`→0px, 고정 폭 점유 없음)를 열어 코드/심볼/한글 이름 실시간 검색·그룹(선택됨/주요 통화·지수 `majorList+.DXY`/기타 통화 `normalList`)·`↑↓`/`Enter`/클릭 토글(최소 1개 유지)·`Esc`/배경 클릭 닫기를 쓴다. 선택은 `localStorage` 키 `finDash.liveFx.selectedCodes.v1`에 저장하고 2개 이상이면 얇은 칩 행(`#lfxChips`)으로 추가 노출한다(추가 API 호출 0회). 현재가·전일 대비는 변동 자릿수만 세로로 굴러가는 `digit roll`(`420ms cubic-bezier(0.22, 1, 0.36, 1)`, `tabular-nums`, 상승 `--up`/하락 `--down` 틴트 페이드, `prefers-reduced-motion: reduce`에서 즉시 교체)로 갱신하고, USD 당일 Min/Max는 서버 `usdDayRange`(야후)와 `localStorage` 키 `finDash.liveFx.usdRange.v1`(KST `YYYY-MM-DD` 키·자정 리셋)을 병합해 현재가가 범위를 벗어나면 보강하며 현재가 마커 `(rate-low)/(high-low)`를 표시한다. Edge Function 미배포·오류·네트워크 실패 시에는 기존 점수·차트에 영향 0으로 배지 안에만 `장중 참고 — (일시 오류)`를 조용히 표시한다. 응답의 하위 호환 진단 필드 `fallbackUsed`가 `true`이거나 `warnings`가 비어 있지 않으면 배지 표시는 평소처럼 깨끗하게 두고 `title` 툴팁에만 짧은 이유(예: `네이버 수집 실패(SCHEMA_CHANGED) → 야후 파이낸스 대체 중`)를 적는다. **실시간 USD/KRW 환율 바로 옆에는 장중 참고 점수**(`#lfxRef`: `참고 71.86 +1.22p`)를 두어, 확정 v5 점수 중 A축 25점만 현재 장중 USD/KRW로 다시 계산한다 — `A = Σ w_i × clamp((8 − dev_i)/16, 0, 1)`, `dev_i = (rate/ma_i − 1) × 100`, `w = {1M:3, 3M:4, 6M:5, 1Y:5, 2Y:4, 3Y:4}`, `ma_i`는 확정 스냅샷의 A항목 기간 평균(`primary_score`/`v5_candidate`의 `categories[A].detail` → 없으면 `evaluation.period_averages`). `delta = A_live − A_confirmed(확정 평가 환율 기준)`이고 `liveScore = clamp(확정 v5 점수 + delta, 0, 100)`이므로 장중 환율이 확정 평가 환율과 같으면 증감이 `0.00p`이고 점수는 확정 점수와 정확히 같다. B~E 75점은 확정값 고정이며 확정 점수·등급·차트·MD는 바뀌지 않는다. 환율이 갱신될 때마다(최초 호출·120초 자동 폴링·수동 새로고침) 자동 재계산하고 점수·증감은 `digit roll`(상승 `--v5-good`·하락 `--v5-bad`·`0.00p` 중립), 안내 문구 `참고 추정 점수 — A축 25점 실시간 · B~E 75점은 오전 확정 고정`과 `title` 툴팁을 붙이고, 데이터가 없으면 `—`와 사유 툴팁(no-v5·no-a·no-live)으로 안전 폴백하며, 메인 통화가 USD/KRW가 아니면 숨긴다. **Edge Function 배포는 수동**이며 이 저장소는 소스만 커밋한다(미배포 상태에서는 오류 문구만 표시).
- **MD 복사 이중 모드**: 헤더의 `📋 MD 복사` 메인 버튼은 두 탭을 합친 **전체 MD**를 복사하고, ▾ 드롭다운에서 **현재 탭 MD 복사** / **전체 MD 복사**를 고른다. 탭별 MD는 `TABS`의 `buildMarkdown` 훅으로 순수 데이터에서 만들며(미방문 지연 탭 포함), 전체 MD에는 공통 메타 헤더(기준일·확정 기준일·동기화 시각·버전·`- 전체 목차: [1] 환전 판단 · [2] 거시 환경`)를 붙인다. 클립보드 권한이 거부되면 `<textarea>` 폴백으로 복사한다.
- 탭 1(환전 판단)의 상단 배너 바로 아래(첫 화면)에 **「오늘의 판단 4문 4답」 카드**(`#fourqCard`, `sections/html/32-fourq.html`·`sections/js/45-fourq.js`·`sections/styles/45-fourq.css`)가 있다. Q1 지금 유리한가(v5 등급·점수·70점 기준선·1Y 괴리·환율 백분위·v4 참고) · Q2 어제보다 유리해졌나(`evaluation_snapshots` 최근 12행에서 확정일 자동 선택 후 최근 확정일 vs 직전 확정일 Δ점수·A~E 요인별 변화 상위 3개) · Q3 왜 그렇게 판단했나(v5 A~E 득점/배점 막대) · Q4 추가 환율 하락 위험(경상수지/GDP·수출 3M YoY 백분위, 1Y 최저 여력, MACRO 경보 발동 수, 외국인 63일 수급, 반등 조건 C1~C4). **기본 상태는 접힘**(약 52px 요약 칩 4개 + `펼치기 ▼`)이고 `펼치기/접기` 토글로 펼치며 선택은 브라우저 `localStorage` 키 `fx_dash_4q_expanded`(`'1'`이면 펼침)에 저장된다. 모바일 390px에서는 접힘 시 요약 칩 2×2 그리드, 펼침 시 1열 스택이고 가로 스크롤은 없다. v5 스냅샷이 없으면 v4 기준으로 폴백하고, 상단 배너 한 줄 문구도 v5 기본 점수 기준(`현재는 {등급} 국면입니다 — v5 XX.XX점 (어제보다 ±X.XX점 · 환율 X,XXX.XX원)`)으로 통일된다. 각 Q 카드의 `?` 도움말 4곳과 6문 6답 6곳·레버리지 패널·거시 요약 배지·매력도 점수 패널 도움말이 더해져 도움말 버튼은 모두 38곳이다(주요 KPI 카드 5 · 차트 패널 9 · 실질금리·신용 카드 3 · v5 영역 10 · 4문 4답 4 · 6문 6답 6 · 거시 요약 1, DB 스키마 변경 없음).
- **확정 기준일 자동 선택(VAL-003, 원천 시차 없는 최신 확정일)**: `evaluation_snapshots` 최근 12행(`evaluation_date`·`created_at` 내림차순)을 읽어 같은 날짜 중복은 최신 `created_at` 1행만 남기고, `payload_json.validation_inputs.percentile_basis_date === evaluation_date`가 정확히 일치하는 확정 행 중 가장 최근 행을 메인(`v5.meta`·`v5.snapshot`), 그 이전 날짜의 확정 행을 Δ 비교(`v5.prevMeta`·`v5.prevSnapshot`)로 고른다. 확정 행보다 더 최신인 시차/잠정 행(예: 평가일 `2026-12-23` · 백분위 기준일 `2026-12-22`, 점수 64.76)은 `v5.skippedProvisional`에 기록하고 표시에서 건너뛰므로 화면은 `2026-12-22`(64.82 vs 12-21 63.38 = **+1.44**)를 보여 준다. 확정 행이 0건이면 최신 행 폴백(`selectionMode='fallback'`)이다. 배너 기준일은 확정 시 `확정 기준일 YYYY-MM-DD` + 초록 배지 `VAL-003 일치 (확정)`, 폴백 시 `기준일 YYYY-MM-DD` + `VAL-003 미일치 (잠정)`이고, 건너뛴 잠정 행은 데스크톱 인라인 `ⓘ YYYY-MM-DD 잠정(백분위 MM/DD 대기) 자동 건너뜀`, 모바일 390px은 짧은 배지 `확정일 MM/DD`(줄바꿈 없음) + `ⓘ` 툴팁 버튼으로 표시한다. 4문 4답·v5 품질 바·`ⓘ` 동기화 정보·MD 복사에도 확정 기준일과 건너뛴 잠정 행을 반영하고, `insight_results`는 선택된 스냅샷의 `evaluation_date` 행만 사용한다(DB 스키마 변경 없음).
- 차트 공통 UX(v4 Chart.js 9개 캔버스·v5 SVG 6개 모두, 레버리지 통합 비교 차트 `#chartLeverage` 포함): 호버·터치 시 **십자(+) 크로스헤어**(세로·가로 점선)와 활성 점, **X축 날짜 알약·Y축 값 알약**(고대비, 차트 단위·scale 표기), **우측 끝 최신값 상시 배지**(기본 계열 = 첫 번째 보이는 계열의 마지막 값), **범례 클릭 토글**(숨긴 계열은 흐리게+취소선, 마우스 포인터, 마지막 남은 계열은 숨기지 않음; v5는 보이는 계열 기준으로 Y축 재스케일). v4 점수 배점 가로 막대 차트는 범례를 두지 않고 최신값 배지 없이 십자 크로스헤어·축 라벨만 표시한다. v5 SVG 차트는 크로스헤어·축 알약·툴팁을 HTML 오버레이로 그려 라이트/다크 테마 토큰을 따른다.
- 헤더의 `ⓘ` 버튼(테마 버튼과 로그아웃 버튼 사이)은 **데이터 동기화 정보** 팝오버를 연다. 상태 배지(`정상 최신` / `일부 누락` /
  `v5 미연동` / `v5 일부 누락`), v4 보고서 생성 시각(`reports.generated_at`)·v5 스냅샷 생성 시각
  (`evaluation_snapshots.created_at`)·확정일 선택(확정 기준일 · VAL-003 일치 · 건너뛴 잠정 행)·대시보드 조회 시각(`loadAll()` 완료 시점)을 KST(`YYYY-MM-DD HH:MM KST`)로 보여 주고,
  평가 기준일이 전일(또는 직전 영업일)로 표시되는 이유와 확정 스냅샷 자동 선택·더 최신 잠정 스냅샷 건너뜀을 안내한다. 바깥 클릭·`Escape`로 닫히며 DB 스키마 변경은 없다.
- 📋 MD 복사(전체 MD)에는 공통 메타 헤더 뒤에 `## [1] 환전 판단`(최상단 `## 오늘의 판단 4문 4답` 요약 블록 — v5 미연동 시 생략 — 과 1~5절) → `## [2] 거시 환경`(6문 6답·6~12절·`## 10. v5 거시지표·통합 인사이트`·`## 11. 투자자 레버리지` — Z-score 최신값·Pearson r 한 줄 포함) → `## 참고` 순으로 두 탭이 이어진다. 요약 지표·핵심 KPI와 §10에 `v5 기본 점수`를 먼저, `v4 비교·참고`를 뒤에 적으며, 리포트 줄 아래에 v5 스냅샷 생성 시각(KST)이 함께 적힌다(v4 전용 모드에서는 미연동 안내 한 줄). 탭 1 MD에는 거시 탭 내용이 거시 환경 탭 MD에서 볼 수 있다는 안내 한 줄이 붙는다.
- 구조·인증·RLS·데이터 흐름은 [docs/Architecture.md](docs/Architecture.md), 테이블·컬럼 계약은
  [schema/ddl_supabase.md](schema/ddl_supabase.md)에 있다.

## 3. 배포본은 어떻게 만들어지나

`fin-dashboard.html`은 손으로 고치는 파일이 아니라 **로컬 빌드 산출물**이다. 빌드 소스는 이 저장소가 아니라
작업 환경의 `fx-dashboard-build/`(저장소 밖)에 있다.

```bash
# 빌드 소스 폴더(fx-dashboard-build/)에서
export SUPABASE_URL="https://<프로젝트>.supabase.co"      # 공개 URL
export SUPABASE_PUBLISHABLE_KEY="sb_publishable_..."      # 공개 키
python3 build.py                    # → 이 저장소의 fin-dashboard.html
python3 build.py --check            # 쓰지 않고 조립·검사만
python3 verify_dashboard.py         # 계약 검증(정적 + headless 브라우저)
```

- `sections/` 82개 섹션을 `manifest.json` 순서로 이어 붙여 한 파일을 만든다.
- `dashboard-contract.json`(57개 항목 · 정적 638건 + 실행 300건 = 938건)과 `verify_dashboard.py`가 기능 유실을 검사한다.
  브라우저 없이 빠르게 보려면 `python3 verify_dashboard.py --static-only`(2026-12-29 장중 참고 점수·증감 추가 후 638/638 통과).
- 전체 검증(정적 626 + headless Chromium 실행 300 = 926건) 장면은 `login` · `app`(v5 연동) ·
  `app_dark` · `mobile`(390×844) · `mobile_login` · `app_v4only`(v5 테이블 없음) · `app_v5tables`(스냅샷 없이 테이블만)이다.
  2026-12-16 v5 기준 354/354 통과, 2026-12-18 `ⓘ` 추가 후 정적 210/210, 2026-12-19 차트 UX 추가 후 정적 231/231, 2026-12-23 v5 운영 기본 점수 전환 후 정적 237/237, 같은 날 4문 4답 카드 추가 후 정적 273/273, 2026-12-24 확정일 자동 선택 추가 후 정적 305/305, 2026-12-25 2탭 분리(6문 6답·레버리지 패널·이중 MD 복사) 후 정적 421/421, 같은 날 레버리지 통합 비교 차트 추가 후 정적 454/454, 2026-12-25 UX v3(Hero·게이지·신선도 배지·Δ 칩·대기 카드·독립 MD 복사·차트 기준선/툴팁/스켈레톤) 추가 후 정적 536/536 통과, 2026-12-28 칸소(Kanso) UI 보정 + A안 Liquid Glass Pill Bulge 탭 바 추가 후 정적 575/575 통과, 2026-12-29 장중 참고 환율 배지·커맨드 팔레트·USD 당일 범위·digit roll(+ 업스트림 진단 툴팁) 추가 후 정적 626/626 통과, 같은 날 장중 참고 점수·증감(확정 v5 점수 중 A축 25점만 실시간 재계산) 추가 후 정적 638/638 통과(실행 300건은 Chromium이 있는 환경에서 확인하고, 브라우저가 없는 환경에서는 jsdom 대체 테스트 `leverage_compare_jsdom_test.js`·`twotab_jsdom_test.js`·`confirmed_date_jsdom_test.js`·`fourq_card_jsdom_test.js`·`v5_primary_jsdom_test.js`·`sync_info_jsdom_test.js`·`chart_ux_jsdom_test.js`·`ux_v3_jsdom_test.js`·`kanso_liquid_tabbar_jsdom_test.js`·`live_fx_jsdom_test.js`로 확인한다).
- 산출물에는 빌드한 소스 리비전을 나타내는 표시가 없다. 어느 소스에서 나온 파일인지 확인하려면
  빌드를 다시 돌려 결과를 비교한다(RoadMap `RM-002`).
- 저장소에는 **산출물만** 커밋한다. 빌드 소스·모의 데이터·검증 산출물은 커밋하지 않는다.

## 4. 저장소 받기

```bash
git clone https://github.com/allsteady/allsteady.github.io.git
cd allsteady.github.io
chmod +x .githooks/pre-commit .githooks/commit-msg scripts/verify_commit_docs.py   # 실행 비트 복원
git config --local core.hooksPath .githooks                                       # 훅 설치
```

## 5. 작업 문서 3종

| 문서 | 역할 | ID | 상태 값 |
|---|---|---|---|
| [docs/fin-dashboard_RoadMap.md](docs/fin-dashboard_RoadMap.md) | 앞으로 할 일 | `RM-NNN` | `계획` · `진행` · `완료` |
| [docs/fin-dashboard_Backlog.md](docs/fin-dashboard_Backlog.md) | 발견한 작은 개선 거리 | `BL-NNN` | `대기` · `진행` · `완료` |
| [docs/fin-dashboard_History.md](docs/fin-dashboard_History.md) | 끝나고 검증까지 마친 변경 | `CH-YYYYMMDD-NNN` | (행 자체가 완료 기록) |

표의 열 순서는 템플릿으로 고정되어 있다. 열을 바꾸면 훅이 "표 헤더가 템플릿과 다릅니다"로 중단하므로,
바꿀 때는 `scripts/verify_commit_docs.py`의 `COLUMNS`도 함께 고친다.

## 6. 커밋 메시지 메타데이터

```
Docs-Done: RM-001, BL-002        # 이번 커밋에서 완료하는 작업 ID(쉼표·공백 구분)
Docs-Verify: verify_dashboard.py --static-only 118/118 통과   # 완료한 작업의 검증 방법·결과
Docs-Source: 커밋 280c46a         # 완료 기록의 출처(비우면 행의 '관련 링크'로 채움)
Docs-Date: 2026-12-16             # 완료일(비우면 훅 실행일)
Docs-Impact: README, DDL          # 이번 변경의 영향 범위: README · Architecture · DDL
```

- `Docs-Done`의 ID는 `RM-NNN` · `BL-NNN` · `CH-YYYYMMDD-NNN` 형식이어야 한다. 형식 오류·중복·오타는 커밋 중단.
- `Docs-Verify`는 자동 생성되는 History 행의 「검증 방법·결과」가 된다. 완료한 작업이 있는데 이 값이 없으면
  훅은 History 행을 만들지 않고 "완료 범위를 명시할 수 없습니다"로 중단한다.
- `Docs-Impact`에 적은 범위의 대응 파일이 **스테이징되어 있지 않으면** 중단된다:
  `README` → `README.md`, `Architecture` → `docs/Architecture.md`, `DDL` → `schema/` 아래 파일.

예시:

```bash
git commit -F - <<'MSG'
달러 확보 대시보드: 실질금리·신용 섹션 소수 자릿수 정리

Docs-Done: BL-002
Docs-Verify: python3 verify_dashboard.py --static-only 118/118 통과
Docs-Impact: README
MSG
```

## 7. 훅이 하는 일 (6단계, 두 단계로 실행)

검사 대상은 **스테이징 영역(`git diff --cached`)뿐**이다. 작업 디렉터리에만 있는 변경은 커밋 변경으로 보지 않는다.

| 단계 | 하는 일 | 중단 조건 |
|---|---|---|
| Step 1 | 스테이징된 변경과 완료 선언(`Docs-Done`) 읽기, ID 형식·중복·누락·기존 History와의 충돌 검사 | 형식 오류, 같은 ID 재선언, 선언한 ID의 행이 없음, 선언했는데 상태가 `완료`가 아님 |
| Step 2 | RoadMap·Backlog의 `완료` 행을 History 행으로 옮기고 원본 행 제거(History에 같은 ID가 있으면 중복 추가 없이 원본만 제거) | 완료 선언·검증 결과가 없어 완료 범위를 확정할 수 없음 → 자동 생성하지 않고 수동 수정 안내 |
| Step 3 | 이번 커밋에 새로 들어가는 History 행의 완료일·변경 내용·검증 방법/결과 확인 | 필수 칸이 비었거나 날짜 형식이 틀림 |
| Step 4 | 영향 범위 선언(`Docs-Impact`)과 대응 파일의 스테이징 변경 대조 | 선언한 범위의 파일이 스테이징되지 않음 |
| Step 5 | 훅이 문서를 고쳤으면 **자동 스테이징 없이** 중단하고 확인·`git add`·재커밋 방법 출력. 스테이징된 문서와 작업 디렉터리 문서가 다르면(부분 스테이징) 덮어쓰지 않고 충돌 안내 | 문서를 고쳤거나 부분 스테이징 상태 |
| Step 6 | 두 번째 실행에서 이동·검증이 이미 충족되면 추가 수정 없이 통과. 코드가 바뀌었는데 History 행도 완료 선언도 없으면 중단(순수 `docs/` 커밋은 예외) | 기록 없는 코드 커밋 |

**왜 훅이 두 개인가**: Git은 커밋 메시지를 `commit-msg` 단계에만 넘겨 준다(`pre-commit` 단계에는 메시지가 없다).
그래서 표 형식·부분 스테이징·History 필수 항목처럼 메시지가 필요 없는 검사는 `.githooks/pre-commit`이,
`Docs-Done`·`Docs-Impact`·기록 없는 코드 커밋 차단처럼 메시지가 필요한 검사는 `.githooks/commit-msg`가
**같은 검증기**(`scripts/verify_commit_docs.py`)로 수행한다.

**두 번 커밋하는 흐름**(Step 5 때문에 정상):

```text
$ git commit ...                        # 1차: 훅이 docs/를 고치고 중단
✗ 커밋 중단 — Step 5: 훅이 문서를 수정했습니다 — 자동 스테이징하지 않았습니다
  수정된 파일: docs/fin-dashboard_Backlog.md, docs/fin-dashboard_History.md
  확인: `git diff docs/fin-dashboard_Backlog.md docs/fin-dashboard_History.md`
  다음 단계: `git add ...` 후 `git commit` 을 다시 실행하세요.
$ git diff docs/                        # 옮겨진 행 확인
$ git add docs/ && git commit ...       # 2차: 추가 수정 없이 통과
✓ 문서 검증 통과 (스테이징 영역 (HEAD 대비))
```

## 8. 설치·사용

```bash
git config --local core.hooksPath .githooks      # 이 저장소에서 훅 사용
chmod +x .githooks/pre-commit .githooks/commit-msg scripts/verify_commit_docs.py
git config --local core.hooksPath                # 확인 — .githooks 가 나오면 설정됨
```

- 설정은 `.git/config`에 저장된다. 저장소를 새로 받을 때마다 한 번 실행한다.
- 실행 비트는 `git update-index --chmod=+x` 로 Git에도 기록되어 있다(clone 시 그대로 살아난다).
- 설정을 끄려면 `git config --local --unset core.hooksPath`.
- 훅은 `python3`를 찾아 실행한다. 다른 경로를 쓰려면 `DOCS_PYTHON=/path/to/python3` 지정.

## 9. 독립 실행(CI)과 우회 방지

훅은 `git commit --no-verify`로 건너뛸 수 있으므로, 같은 규칙을 읽기 전용 모드로 따로 돌린다.

```bash
python3 scripts/verify_commit_docs.py --check                  # 스테이징 영역 검사(문서를 고치지 않음)
python3 scripts/verify_commit_docs.py --check --msg-file msg.txt  # 커밋 메시지까지 포함해 검사
python3 scripts/verify_commit_docs.py --ci                     # HEAD 커밋 검사(부모 대비)
python3 scripts/verify_commit_docs.py --ci --rev <sha> --base <sha>   # 특정 커밋 범위 검사
```

- 종료 코드: `0` 통과, `1` 규칙 위반, `2` 검증 불가(문서 형식 오류·git 오류).
- `--check`·`--ci`는 **문서를 수정하지 않는다.** "완료 행이 History로 옮겨지지 않음" 같은 상태는 실패로 보고한다.
- **이 저장소에는 현재 CI가 없다**(`.github/workflows/` 없음). GitHub Actions 예시는
  `docs/ci-docs-check.yml.example` 에 있고, 켜려면 `.github/workflows/docs-check.yml` 로 복사해 커밋한다.

## 10. 규칙 세부

- **스테이징만 본다**: `git diff --cached`. 미스테이징 변경은 검사하지 않는다.
- **부분 스테이징 금지**: 스테이징된 문서와 작업 디렉터리의 같은 문서 내용이 다르면 훅이 어느 쪽을 고쳐야 할지
  알 수 없으므로 덮어쓰지 않고 중단한다. `git add <문서>`(작업 트리 반영) 또는
  `git restore --staged --worktree <문서>`(스테이징 되돌리기)로 맞춘 뒤 다시 커밋한다.
- **순수 `docs/` 커밋 예외**: 바뀐 파일이 모두 `docs/` 아래면 History 추가를 요구하지 않는다(훅이 고친 문서를
  커밋하는 두 번째 실행이 무한히 막히지 않게 하기 위한 규칙).
- **기존 훅과 체인**: `core.hooksPath`를 바꾸면 Git이 `.git/hooks/pre-commit`·`.git/hooks/commit-msg`를 더 이상
  부르지 않으므로, `.githooks/` 훅이 `$GIT_DIR/hooks/` 의 같은 이름 훅(있으면)을 먼저 실행하고 이어서
  `.githooks/pre-commit.d/`·`.githooks/commit-msg.d/` 아래 실행 가능한 파일을 이름 순으로 실행한다.
  기존 훅을 덮어쓰지 않는다.
- **훅이 남긴 상태**: 문서를 고친 실행은 `.git/fin-dashboard-docs-hook-state.json`에 스테이징/작업 트리 해시를
  남겨 다음 실행에서 "훅이 고친 문서가 아직 스테이징되지 않음"과 "부분 스테이징 충돌"을 구분한다. 통과하면 지운다.
