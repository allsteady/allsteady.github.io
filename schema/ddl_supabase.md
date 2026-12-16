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
| `series_id` | 계열 구분, 필터 키(24개 계열) | 문자열 |
| `observation_date` | x축 시각, 정렬·범위 조건 | 날짜 문자열 `YYYY-MM-DD` |
| `value` | y값. `null` 행은 건너뛴다 | 숫자 |

## 2. 계열 ID 계약

페이지가 요청하는 계열 ID는 코드 상수로 고정되어 있다. 여기 없는 계열은 화면에 나타나지 않는다.

| 묶음 | 개수 | 예 |
|---|---|---|
| 기본(`SERIES_IDS`) | 11 | `USDKRW`, `VIXCLS`, `KR_FOREIGN_NETBUY`, `KR_FOREIGN_NETBUY_RATIO`, `KRX_GOLD_1KG`, `GOLD_INTL_KRW_G` … |
| M2(`M2_SERIES_IDS`) | 3 | `KR_M2_YOY`, `US_M2_YOY`, `M2_YOY_DIFF` |
| 실질금리·신용·단기자금(`MC_SERIES_IDS`) | 10 | `US_TIPS_10Y`, `US_BEI_10Y`, `KR_US_SHORT_SPREAD`, `US_HY_YIELD`, `US_CCC_YIELD`, `US_HY_CCC_SPREAD` … |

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
