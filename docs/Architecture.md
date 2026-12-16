# fin-dashboard 아키텍처

`allsteady.github.io` 저장소의 주 산출물인 `fin-dashboard.html`(달러 확보 · 금·은 대시보드)의 현재 구조를
사실 기준으로 적는다. 2026-12-16 저장소 상태(`master` 커밋 `280c46a`)와 빌드 소스 `fx-dashboard-build/`를
직접 확인해 정리했다. 표·제목 번호는 `scripts/verify_commit_docs.py`와 무관하지만, 구조·데이터 경로·디렉터리
구성이 바뀌면 이 문서를 함께 고쳐 스테이징한다(`Docs-Impact: Architecture`).

## 1. 한 줄 요약

빌드 시점에 **정적 HTML 한 파일**로 조립되고, GitHub Pages가 그 파일을 그대로 서빙하며, 브라우저가
**Supabase Auth로 로그인한 세션**으로 Supabase 테이블을 **읽기 전용**으로 조회해 **Chart.js**로 그린다.
서버 측 코드·서버 렌더링·번들러는 없다.

## 2. 배포 구조

```
GitHub 저장소 allsteady/allsteady.github.io (public, master)
        │  push (사람이 직접)
        ▼
GitHub Pages 사용자 사이트  https://allsteady.github.io/   ── master 루트를 그대로 서빙
        │
        └── /fin-dashboard.html   (약 128KB 단일 파일, 2026-12-16 130,676 bytes)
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
      └─ PostgREST   : reports · rolling_windows · observations  (SELECT만)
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
- 기본 창은 최근 36개월(`MAX_MONTHS`) + 200일 여유(이동평균 워밍업)다.
- `reports.payload_json`이 화면 문구·표의 원천이고, 계열 값은 `observations`에서 따로 받아 그린다.
- 로딩 순서: 최신 보고서 → 이동평균 → 기본 계열(첫 화면) → 실질금리·신용·단기자금(뒤이어). 첫 화면 체감 속도를
  위해 두 번째 묶음을 미룬다.
- 일부 계열을 읽지 못하면 오류 상자에 계열 ID를 나열하고 나머지는 그대로 그린다.

## 6. 화면 구성

- 로그인 화면(등대 SVG 엠블럼) → 앱 셸.
- 상단: 제목·기준일·사용자(이메일 · 읽기 전용)·테마 전환·📋 MD 복사.
- 오늘의 상태 배너 1개, KPI 카드 5개, M2 3종 표기(한·미·Gap), 실질금리·신용·단기자금 카드 3개.
- 차트 캔버스 8개: `chartFx`, `chartMacro`, `chartScore`, `chartGold`, `chartEtf`, `chartM2`, `chartReal`, `chartCredit`
  (패널 1~7 + 점수 서브차트).
- 패널: 1 원·달러 환율·이동평균 / 2 거시 심리·5요인 배점 / 3 국내 금·김치 프리미엄 / 4 금·은·IAU·SLV /
  5 한·미 M2 / 6 실질금리·기대인플레 / 7 미국 신용.
- 보조 기능: 라이트·다크 테마(`localStorage` 키 `fin-dashboard-theme`, 첫 페인트 전 인라인 스크립트로 적용),
  화면 내용을 마크다운으로 복사, 반응형(모바일 390×844 검증 장면 존재).

## 7. 빌드 파이프라인(저장소 밖)

`fin-dashboard.html`은 저장소 밖 `fx-dashboard-build/`에서 조립한다.

```
fx-dashboard-build/
  sections/           51개 섹션(manifest.json 순서대로 이어 붙임)
    00-doc-head.html  문서 머리말·메타·테마 선적용
    01~02 styles...   <style> 열고 닫기 + styles/*.css
    html/             로그인·앱 셸·헤더·상태 바·배너·KPI·패널 1~7·실질금리/신용 섹션·각주
    03~04 scripts... <script> 열고 닫기 + js/*.js
  build.py            섹션 조립 + 자리표시자(URL·키) 치환 + 안전 점검 → fin-dashboard.html
  check_syntax.py     인라인 스크립트 구문 검사
  dashboard-contract.json  유지해야 할 요소·동작 21개 항목
  verify_dashboard.py 계약 검증(정적 118건 + headless Chromium 실행)
  tests/              모의 데이터·Supabase 스텁·Chart.js 벤더(외부 네트워크 없이 검증)
  dist/               로컬 검증용 산출물(가짜 자격증명) — 저장소에 넣지 않는다
```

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

- **단일 128KB HTML**: 빌드 소스는 저장소 밖에 있고, 저장소에는 산출물만 있다. 따라서 GitHub에서의 코드 리뷰는
  사실상 불가능하고, 변경 이력은 커밋 메시지와 `docs/fin-dashboard_History.md`로만 남는다.
- **CI 없음**: `.github/workflows/` 가 없다. 커밋 전 검증은 로컬 훅에 의존하며 `--no-verify` 로 우회할 수 있다.
  `--ci` 모드와 Actions 예시는 준비되어 있으나 켜지 않았다.
- **빌드 재현성**: 산출물에 소스 리비전 표시가 없어, 배포본이 어느 섹션 상태에서 나왔는지 저장소만으로는 알 수 없다.
- **CDN 의존**: 차트·Supabase 클라이언트를 CDN에서 받는다. CDN 장애 시 화면이 뜨지 않는다.
- **예전 자산 공존**: 루트의 jQuery Mobile 예제·여행 페이지가 같은 도메인에 계속 배포된다.
