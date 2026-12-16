# Supabase 읽기 계약 (fin-dashboard)

`fin-dashboard.html`이 의존하는 Supabase 테이블·컬럼·정책 전제를 적는다.

- 이 문서는 **페이지 코드가 실제로 읽는 계약**을 정리한 것이다. 테이블을 만드는 원본 DDL(생성 스크립트·마이그레이션)은
  이 저장소에 없고, 데이터를 적재하는 쪽(수집·보고서 파이프라인)에서 관리한다.
- 페이지는 **읽기 전용**이다(`insert` · `update` · `upsert` · `delete` 호출 없음).
- 계약이 바뀌면(테이블·컬럼 이름, 읽는 컬럼, 정책 전제) 커밋 메시지에 `Docs-Impact: DDL` 을 적고 이 파일을 함께
  스테이징한다. 훅이 `schema/` 아래 스테이징 변경을 확인한다.
- 프로젝트 URL·키 값은 이 문서에 적지 않는다(공개 저장소). 키는 페이지에 publishable 키만 들어 있다.

## 1. 테이블과 컬럼

### `reports` — 최신 보고서 1행

페이지는 `as_of_date` 내림차순, `report_id` 내림차순으로 **1행만** 읽는다(`limit 1`).

| 컬럼 | 페이지에서의 용도 | 사용 기준 타입 |
|---|---|---|
| `report_id` | 정렬 보조 키, 보고서 식별 | 문자열/숫자(비교만 함) |
| `as_of_date` | 기준일 표시, 조회 기간(최근 36개월) 계산의 기준 | 날짜 문자열 `YYYY-MM-DD` |
| `generated_at` | "생성 …" 표시, 마크다운 내보내기 | 타임스탬프 문자열 |
| `one_line_conclusion` | 배너 한 줄 요약 | 문자열 |
| `score` | 달러 확보 매력도 점수 | 숫자 |
| `grade` | 점수 구간 이름 | 문자열 |
| `verification_status` | 보고서 검증 상태 표시 | 문자열 |
| `payload_json` | 화면 문구·표·KPI·패널 값의 원천. 문자열이면 `JSON.parse` | json/jsonb 또는 JSON 문자열 |

### `rolling_windows` — 이동평균 창

이동평균 대상 7개 `series_id`(`USDKRW`, `KRX_GOLD_1KG`, `GOLD_INTL_KRW_G`, `GOLD_INTL_USD_G`,
`SILVER_INTL_USD_G`, `IAU_USD_G`, `SLV_USD_G`)로 필터해 읽는다.

| 컬럼 | 페이지에서의 용도 | 사용 기준 타입 |
|---|---|---|
| `series_id` | 계열 구분, 필터 키 | 문자열 |
| `window_label` | 창 이름. 페이지는 `1Y` · `2Y` · `3Y` 키로 이동평균을 읽는다(다른 라벨은 무시) | 문자열 |
| `window_start` / `window_end` | 창 기간 표시 | 날짜 문자열 |
| `rolling_mean` | 이동평균 값, 이동평균선 | 숫자 |
| `observation_count` | 창 안 관측치 수 표시 | 정수 |

### `observations` — 계열 관측값

`series_id` 별로 `observation_date >= 시작일` 조건으로 읽고, `observation_date` 오름차순으로
1,000행(`PAGE`)씩 최대 40회 페이지네이션한다.

| 컬럼 | 페이지에서의 용도 | 사용 기준 타입 |
|---|---|---|
| `series_id` | 계열 구분, 필터 키(24개 계열 + v5 원천 계열) | 문자열 |
| `observation_date` | x축 시각, 정렬·범위 조건 | 날짜 문자열 `YYYY-MM-DD` |
| `value` | y값. `null` 행은 건너뛴다 | 숫자 |
| `quality_status` | v5 평가 환율·최신 환율 분리용(`USDKRW` 최근 8행만) | 문자열(`validated`, `provisional_intraday` 등) |

### v5 확장 테이블(선택 · RM-011 적용 후)

v5 영역은 아래 테이블이 **있을 때만** 읽는다. 아직 라이브 Supabase에 없으면(PostgREST `PGRST205` 등) 각 조회 실패를 내부 목록에만
남기고 화면에는 "v5 미연동(RM-011 대기)" 안내를 표시하며, v4 화면은 그대로 렌더링한다. 모두 읽기 전용 SELECT다.

| 테이블 | 페이지가 읽는 컬럼 | 방식 |
|---|---|---|
| `evaluation_snapshots` | `snapshot_id`, `evaluation_date`, `evaluation_rate`, `evaluation_rate_date`, `latest_rate`, `latest_rate_date`, `model_version`, `payload_json`, `created_at` | `evaluation_date`·`created_at` 내림차순 `limit 1` |
| `insight_results` | `id`, `rule_id`, `rule_version`, `evaluation_date`, `status`, `severity`, `statement_type`, `title`, `evidence_json`, `coverage`, `limitations_json`, `snapshot_id`, `created_at` | `rule_id` ∈ `MACRO-01~10`, `evaluation_date`·`id` 내림차순, 규칙별 최신 1행 |
| `derived_observations` | `metric_id`, `observation_date`, `value`, `unit`, `inputs_json`, `status`, `note` | 최신값 3개 주기 창(일 45일·주 60일·월/분기 400일) + 차트용 이력 6개(1,000행 페이지네이션) |
| `collection_state` | `metric_id`, `frequency`, `status`, `last_observation_date`, `observation_count`, `message` | 전체(`limit 200`) — 데이터 품질 바·ISM PMI 불가 표시 |
| `metric_definitions` | `metric_id`, `name_ko`, `area`, `provider`, `frequency`, `catalog_status`, `substitute_for`, `cny_substitute`, `limitation` | 전체(`limit 200`) — CNY 대체 등 한계 문구 |

- `evaluation_snapshots`가 없고 나머지 v5 테이블만 있으면 `derived_observations`·`insight_results`·`collection_state`·
  `metric_definitions`·`observations`로 통합 인사이트·거시 패널 6종·품질 바를 조립한다(v5 후보 점수 비교는 스냅샷 연동 후 표시).
- `derived_observations`에서 읽는 주요 `metric_id`: `US_HY_OAS_PERCENTILE`, `US_HY_OAS_STATE`, `US_CCC_OAS_STATE`,
  `US_BBB_OAS_STATE`, `US_HY_OAS_DELTA_20D`, `US_CCC_OAS_DELTA_60D`, `US_HY_BBB_OAS_GAP`, `US_CCC_HY_OAS_GAP`,
  `US_CCC_BBB_OAS_GAP`, `US_NET_LIQUIDITY`, `US_NET_LIQUIDITY_4W_CHANGE`, `US_NET_LIQUIDITY_13W_CHANGE`,
  `US_NET_LIQUIDITY_4W_CONTRIB_FED`·`_TGA`·`_RRP`·`_TOTAL`, `US_NET_LIQUIDITY_YOY`, `US_RESERVES_4W_CHANGE`,
  `US_RESERVES_ASSET_RATIO`, `US_TGA_20D_CHANGE`, `US_RRP_20D_CHANGE`, `US_SAHM_RULE`, `US_SAHM_RULE_BAND`,
  `US_INITIAL_CLAIMS_MA4`, `US_INITIAL_CLAIMS_YOY`, `US_CONTINUED_CLAIMS_MA4`, `KR_CA_GDP_RATIO`, `KR_CA_TTM`,
  `KR_CA_TTM_CHANGE`, `KR_EXPORTS_YOY`, `KR_EXPORTS_3M_YOY`, `KR_SEMICON_EXPORTS_YOY`, `KR_SEMICON_CONTRIBUTION`,
  `KR_SEMICON_EXPORT_SHARE`, `KR_EXT_DEBT_RESERVES_RATIO`, `KR_FX_RESERVES_3M_CHANGE`, `KR_FX_RESERVES_YOY`,
  `ASIA_FX_INDEX`, `KRW_REL_STRENGTH_20D`·`_60D`·`_120D`·`_252D`, `DXY_BROAD_RETURN_GAP`, `GOLD_SILVER_RATIO`,
  `GSR_PERCENTILE_10Y`, `GSR_MEAN_10Y`, `GSR_MEDIAN_10Y`, `GSR_STDEV_10Y`, `GSR_ZSCORE_10Y`, `GSR_ZSCORE_LEVEL_10Y`,
  `GSR_THRESHOLD_SIGNAL`, `GSR_MONTHLY_20Y_PERCENTILE`, `GSR_MONTHLY_20Y_MEAN`.

## 2. 계열 ID 계약

페이지가 요청하는 계열 ID는 코드 상수로 고정되어 있다. 여기 없는 계열은 화면에 나타나지 않는다.

| 묶음 | 개수 | 예 |
|---|---|---|
| 기본(`SERIES_IDS`) | 11 | `USDKRW`, `VIXCLS`, `KR_FOREIGN_NETBUY`, `KR_FOREIGN_NETBUY_RATIO`, `KRX_GOLD_1KG`, `GOLD_INTL_KRW_G` … |
| M2(`M2_SERIES_IDS`) | 3 | `KR_M2_YOY`, `US_M2_YOY`, `M2_YOY_DIFF` |
| 실질금리·신용·단기자금(`MC_SERIES_IDS`) | 10 | `US_TIPS_10Y`, `US_BEI_10Y`, `KR_US_SHORT_SPREAD`, `US_HY_YIELD`, `US_CCC_YIELD`, `US_HY_CCC_SPREAD` … |
| v5 원천(`observations`, 선택) | 14 | `USDKRW`(품질 상태), `US_HY_OAS`, `US_CCC_OAS`, `US_BBB_OAS`, `USDCNY`, `USDJPY`, `FX_USD_TWD`, `DTWEXBGS`, `DXY_RECON`, `US_FED_ASSETS`, `US_TGA_WEDNESDAY`, `US_ON_RRP`, `US_BANK_RESERVES`, `US_UNEMPLOYMENT` |

계열을 추가·삭제하려면 페이지 상수와 이 표, 그리고 데이터 적재 쪽을 함께 맞춘다.

## 3. 인증·RLS 전제

- 페이지는 이메일·비밀번호 로그인(`signInWithPassword`)으로 세션을 얻은 뒤에만 읽는다.
  로그인 전에는 어떤 수치도 요청하지 않는다.
- 읽기 권한은 `authenticated` 역할의 SELECT를 전제로 한다. 권한이 없으면 페이지는
  "데이터 접근이 거부되었습니다 … RLS 정책(`TO authenticated` SELECT)을 확인해 주세요"를 표시한다.
- 익명(`anon`) 역할의 권한 수준은 이 저장소에서 확인할 수 없다(설정이 저장소에 없다). 익명 접근을 열어 두었다면
  이 문서와 `docs/Architecture.md` 4장에 그 사실을 적어야 한다.
- 쓰기 정책은 페이지와 무관하다. 페이지는 쓰기 요청을 보내지 않는다.

## 4. 바뀌었을 때 확인할 것

1. 컬럼 이름·의미가 바뀌면: 이 파일과 `docs/Architecture.md` 5장, 페이지 코드(`from(...)`, `select(...)`)를 함께 고친다.
2. 테이블이 늘거나 읽는 방식(정렬·페이지네이션·필터)이 바뀌면: 이 파일 1장을 고친다.
3. 정책 전제가 바뀌면(예: 익명 읽기 허용): 3장을 고치고, 필요하면 페이지의 로그인 전 차단 로직을 검토한다.
4. 커밋: `Docs-Impact: DDL`(+ Architecture)로 선언하고 `schema/` 변경을 스테이징한다.
