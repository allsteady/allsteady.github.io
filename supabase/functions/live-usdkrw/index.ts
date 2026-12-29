// Supabase Edge Function: live-usdkrw
//
// fin-dashboard.html 의 「장중 참고 환율」 배지 · 커맨드 팔레트(노출 통화 선택) · USD 당일 Min/Max 용
// 준실시간 환율 프록시. 1회 호출로 통화를 일괄 수집한다.
//
//   1차  네이버 금융 일괄  https://api.stock.naver.com/marketindex/exchange
//        (majorList 6 + normalList 59 = 65행 → 중복 코드 제거 후 61종, .DXY 포함)
//        + 야후 spark(KRW=X) 당일 regularMarketDayLow / High → usdDayRange
//   2차  (네이버 실패 시) 야후 spark 복수 심볼 KRW=X, EURKRW=X, JPYKRW=X, CNYKRW=X (JPY ×100 보정)
//   3차  (야후도 실패 시) https://www.floatrates.com/daily/usd.json (USD 단독, stale=true)
//
// 관측성(2026-12-29): 업스트림 응답 구조 변경·실패를 Supabase Dashboard → Edge Functions → live-usdkrw → Logs
//   에서 바로 볼 수 있도록 실패를 조용히 삼키지 않고 구조화 JSON(console.error)으로 남긴다.
//     { event: "live_fx_upstream_error", provider, reason, detail, httpStatus, durationMs, ts }
//   reason 은 "HTTP_ERROR" | "TIMEOUT" | "INVALID_JSON" | "SCHEMA_CHANGED" | "NETWORK_ERROR".
//   * Authorization / JWT / 쿠키 / 요청 헤더는 절대 로그에 남기지 않는다.
//   * 200 응답에는 하위 호환을 유지하는 진단 필드 fallbackUsed(boolean) · warnings(문제 있을 때만 []) 를 더하고,
//     502 응답에는 tried 와 함께 errors[{provider, reason, detail}] 를 담는다.
//
// 서버 메모리 캐시 TTL 120초 · Cache-Control: private, max-age=120 · CORS 허용 Origin 은
// https://allsteady.github.io 뿐. Verify JWT 는 Supabase 프로젝트 설정에서 ON(=true)으로 둔다.
//
// 배포(수동, 저장소에서 자동 배포하지 않음):
//   supabase functions deploy live-usdkrw --project-ref <project-ref>
//   (Dashboard → Edge Functions → live-usdkrw → Verify JWT ON 유지)

const ALLOWED_ORIGINS = new Set(["https://allsteady.github.io"]);
const CACHE_TTL_MS = 120_000;
const FETCH_TIMEOUT_MS = 5_000;
const STALE_AFTER_MS = 60 * 60 * 1000;

type UpstreamReason = "HTTP_ERROR" | "TIMEOUT" | "INVALID_JSON" | "SCHEMA_CHANGED" | "NETWORK_ERROR";

interface FxQuote {
  code: string;
  symbol: string;
  name: string;
  group: "major" | "other";
  rate: number;
  change: number | null;
  changePct: number | null;
  unit: number;
  asOf: string;
}

interface UsdDayRange {
  source: "yahoo";
  low: number;
  high: number;
  asOf: string;
}

interface FxWarning {
  provider: string;
  reason: string;
}

interface LiveFxPayload {
  source: "naver" | "yahoo" | "floatrates";
  sourceLabel: string;
  asOf: string;
  fetchedAt: string;
  stale: boolean;
  cached: boolean;
  fallbackUsed: boolean;
  warnings?: FxWarning[];
  usdDayRange: UsdDayRange | null;
  quotes: FxQuote[];
}

interface UpstreamErrorDetail {
  provider: string;
  reason: string;
  detail: string;
}

let cache: { payload: LiveFxPayload; expiresAt: number } | null = null;
let inflight: Promise<LiveFxPayload> | null = null;

class UpstreamError extends Error {
  provider: string;
  reason: UpstreamReason;
  detail: string;
  httpStatus: number | null;
  durationMs: number | null;

  constructor(
    provider: string,
    reason: UpstreamReason,
    detail: string,
    httpStatus: number | null = null,
    durationMs: number | null = null,
  ) {
    super(detail);
    this.name = "UpstreamError";
    this.provider = provider;
    this.reason = reason;
    this.detail = detail;
    this.httpStatus = httpStatus;
    this.durationMs = durationMs;
  }
}

class UpstreamUnavailableError extends Error {
  errors: UpstreamErrorDetail[];
  constructor(errors: UpstreamErrorDetail[]) {
    super("UPSTREAM_UNAVAILABLE");
    this.name = "UpstreamUnavailableError";
    this.errors = errors;
  }
}

function shortMessage(err: unknown): string {
  const raw = err instanceof Error ? err.message : String(err ?? "");
  return raw.replace(/\s+/g, " ").trim().slice(0, 200) || "unknown error";
}

// 구조화 오류 로그 — 허용된 필드만 남긴다(헤더·토큰·쿠키 없음).
function logUpstreamIssue(
  provider: string,
  reason: string,
  detail: string,
  httpStatus: number | null,
  durationMs: number,
): void {
  try {
    console.error(JSON.stringify({
      event: "live_fx_upstream_error",
      provider,
      reason,
      detail,
      httpStatus,
      durationMs,
      ts: new Date().toISOString(),
    }));
  } catch (_logErr) {
    // 로그 직렬화 실패가 응답을 막지 않는다.
  }
}

function normalizeUpstreamError(err: unknown, provider: string, durationMs: number): UpstreamError {
  if (err instanceof UpstreamError) {
    if (err.durationMs == null) err.durationMs = durationMs;
    if (!err.provider) err.provider = provider;
    return err;
  }
  return new UpstreamError(provider, "NETWORK_ERROR", shortMessage(err), null, durationMs);
}

function corsHeaders(origin: string | null): Record<string, string> {
  const headers: Record<string, string> = {
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, apikey, content-type, x-client-info",
    "Vary": "Origin",
  };
  if (origin && ALLOWED_ORIGINS.has(origin)) headers["Access-Control-Allow-Origin"] = origin;
  return headers;
}

function jsonResponse(body: unknown, status: number, origin: string | null, extra?: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      ...corsHeaders(origin),
      "Content-Type": "application/json; charset=utf-8",
      ...(extra || {}),
    },
  });
}

function toNum(v: unknown): number | null {
  if (typeof v === "number") return Number.isFinite(v) ? v : null;
  if (typeof v === "string") {
    const n = Number(v.replaceAll(",", "").trim());
    return v.trim() !== "" && Number.isFinite(n) ? n : null;
  }
  return null;
}

function round2(v: number): number {
  return Number(v.toFixed(2));
}

function isStale(asOfIso: string, nowMs: number): boolean {
  const parsed = Date.parse(asOfIso);
  return Number.isNaN(parsed) || nowMs - parsed > STALE_AFTER_MS;
}

async function fetchJson(url: string, provider: string): Promise<unknown> {
  const started = Date.now();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
  try {
    let res: Response;
    try {
      res = await fetch(url, {
        headers: {
          "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
          "Accept": "application/json, text/plain, */*",
        },
        signal: controller.signal,
      });
    } catch (err) {
      const msg = shortMessage(err);
      const aborted = controller.signal.aborted || /abort|timeout|timed out/i.test(msg);
      if (aborted) {
        throw new UpstreamError(provider, "TIMEOUT", `timeout after ${FETCH_TIMEOUT_MS}ms`, null, Date.now() - started);
      }
      throw new UpstreamError(provider, "NETWORK_ERROR", msg, null, Date.now() - started);
    }
    if (!res.ok) {
      throw new UpstreamError(provider, "HTTP_ERROR", `HTTP ${res.status}`, res.status, Date.now() - started);
    }
    try {
      return await res.json();
    } catch (err) {
      throw new UpstreamError(provider, "INVALID_JSON", shortMessage(err), res.status, Date.now() - started);
    }
  } finally {
    clearTimeout(timer);
  }
}

// ---------------------------------------------------------------- Yahoo spark
const YAHOO_UNITS: Record<string, { code: string; symbol: string; name: string; unit: number }> = {
  "KRW=X": { code: "FX_USDKRW", symbol: "USD", name: "미국 USD", unit: 1 },
  "EURKRW=X": { code: "FX_EURKRW", symbol: "EUR", name: "유럽 EUR", unit: 1 },
  "JPYKRW=X": { code: "FX_JPYKRW", symbol: "JPY", name: "일본 JPY", unit: 100 },
  "CNYKRW=X": { code: "FX_CNYKRW", symbol: "CNY", name: "중국 CNY", unit: 1 },
};

async function fetchYahooSpark(symbols: string[]): Promise<{
  quotes: FxQuote[];
  usdDayRange: UsdDayRange | null;
  rangeIssue: string | null;
}> {
  const url = `https://query1.finance.yahoo.com/v7/finance/spark?symbols=${
    encodeURIComponent(symbols.join(","))
  }&range=1d&interval=5m`;
  const raw = await fetchJson(url, "yahoo") as {
    spark?: { result?: Array<{ symbol?: string; response?: Array<{ meta?: Record<string, unknown> }> }> };
  };
  const items = raw?.spark?.result;
  if (!Array.isArray(items)) {
    throw new UpstreamError("yahoo", "SCHEMA_CHANGED", "spark.result missing or not array");
  }
  const quotes: FxQuote[] = [];
  let usdDayRange: UsdDayRange | null = null;
  let rangeIssue: string | null = null;
  let usdItemSeen = false;
  let usdPriceMissing = false;
  let usdRangeInvalid = false;

  for (const it of items) {
    const meta: Record<string, unknown> = it?.response?.[0]?.meta ?? {};
    const sym = String(it?.symbol ?? meta["symbol"] ?? "");
    const cfg = YAHOO_UNITS[sym];
    if (!cfg) continue;
    const rawRate = toNum(meta.regularMarketPrice);
    if (sym === "KRW=X") {
      usdItemSeen = true;
      if (rawRate === null) { usdPriceMissing = true; continue; }
    }
    if (rawRate === null) continue;
    const rate = round2(rawRate * cfg.unit);
    const prev = toNum(meta.chartPreviousClose) ?? toNum(meta.previousClose);
    const change = prev !== null ? round2((rawRate - prev) * cfg.unit) : null;
    const changePct = prev !== null && prev !== 0 ? round2(((rawRate - prev) / prev) * 100) : null;
    const ts = toNum(meta.regularMarketTime);
    const asOf = ts !== null ? new Date(ts * 1000).toISOString() : new Date().toISOString();
    quotes.push({
      code: cfg.code,
      symbol: cfg.symbol,
      name: cfg.name,
      group: "major",
      rate,
      change,
      changePct,
      unit: cfg.unit,
      asOf,
    });
    if (sym === "KRW=X") {
      const low = toNum(meta.regularMarketDayLow);
      const high = toNum(meta.regularMarketDayHigh);
      if (low !== null && high !== null && low <= high) {
        usdDayRange = { source: "yahoo", low: round2(low), high: round2(high), asOf };
      } else {
        usdRangeInvalid = true;
      }
    }
  }

  if (!usdItemSeen) rangeIssue = "KRW=X result missing";
  else if (usdPriceMissing) rangeIssue = "KRW=X regularMarketPrice missing";
  else if (usdRangeInvalid || !usdDayRange) rangeIssue = "regularMarketDayLow/High missing or invalid";

  return { quotes, usdDayRange, rangeIssue };
}

// ---------------------------------------------------------------- 1차: 네이버 + 야후 당일 고/저
async function fromNaverAndYahooRange(nowMs: number): Promise<LiveFxPayload> {
  const started = Date.now();
  const [naverRes, yahooRes] = await Promise.allSettled([
    fetchJson("https://api.stock.naver.com/marketindex/exchange", "naver"),
    fetchYahooSpark(["KRW=X"]),
  ]);
  if (naverRes.status !== "fulfilled") {
    throw normalizeUpstreamError(naverRes.reason, "naver", Date.now() - started);
  }

  const raw = naverRes.value as {
    majorList?: unknown;
    normalList?: unknown;
  };
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.majorList) || !Array.isArray(raw.normalList)) {
    throw new UpstreamError(
      "naver",
      "SCHEMA_CHANGED",
      "majorList/normalList missing or not array",
      null,
      Date.now() - started,
    );
  }

  const seen = new Set<string>();
  const mapRow = (row: Record<string, unknown>, group: "major" | "other"): FxQuote | null => {
    const code = String(row?.reutersCode ?? "").trim();
    const rate = toNum(row?.closePrice);
    if (!code || rate === null || seen.has(code)) return null;
    seen.add(code);
    const isJpy = code === "FX_JPYKRW";
    const symbolCode = String(row?.symbolCode ?? "").trim();
    const symbol = symbolCode || code.replace(/^FX_/, "").replace(/KRW$/, "").replace(/^\./, "");
    return {
      code,
      symbol,
      name: String(row?.name ?? row?.fullName ?? code),
      group: code === ".DXY" ? "major" : group,
      rate: round2(rate),
      change: toNum(row?.fluctuations),
      changePct: toNum(row?.fluctuationsRatio),
      unit: isJpy ? 100 : 1,
      asOf: String(row?.localTradedAt ?? new Date(nowMs).toISOString()),
    };
  };

  const quotes: FxQuote[] = [];
  for (const row of raw.majorList as Array<Record<string, unknown>>) {
    const q = mapRow(row, "major");
    if (q) quotes.push(q);
  }
  for (const row of raw.normalList as Array<Record<string, unknown>>) {
    const q = mapRow(row, "other");
    if (q) quotes.push(q);
  }
  if (!quotes.length) {
    throw new UpstreamError("naver", "SCHEMA_CHANGED", "no quotes parsed from majorList/normalList", null, Date.now() - started);
  }
  const usd = quotes.find((q) => q.code === "FX_USDKRW");
  if (!usd) throw new UpstreamError("naver", "SCHEMA_CHANGED", "FX_USDKRW missing", null, Date.now() - started);

  // 네이버는 성공했지만 야후 당일 고/저만 실패/누락된 부분 성공 — 조용히 넘기지 않고 경고로 남긴다.
  const warnings: FxWarning[] = [];
  let usdDayRange: UsdDayRange | null = null;
  if (yahooRes.status === "fulfilled") {
    usdDayRange = yahooRes.value.usdDayRange;
    if (!usdDayRange) {
      const detail = yahooRes.value.rangeIssue || "regularMarketDayLow/High missing or invalid";
      logUpstreamIssue("yahoo", "SCHEMA_CHANGED", detail, null, Date.now() - started);
      warnings.push({ provider: "yahoo", reason: "SCHEMA_CHANGED" });
    }
  } else {
    const ye = normalizeUpstreamError(yahooRes.reason, "yahoo", Date.now() - started);
    logUpstreamIssue("yahoo", ye.reason, ye.detail, ye.httpStatus, ye.durationMs ?? (Date.now() - started));
    warnings.push({ provider: "yahoo", reason: ye.reason });
  }

  const payload: LiveFxPayload = {
    source: "naver",
    sourceLabel: "네이버 금융",
    asOf: usd.asOf,
    fetchedAt: new Date(nowMs).toISOString(),
    stale: isStale(usd.asOf, nowMs),
    cached: false,
    fallbackUsed: false,
    usdDayRange,
    quotes,
  };
  if (warnings.length) payload.warnings = warnings;
  return payload;
}

// ---------------------------------------------------------------- 2차: 야후 복수 심볼
async function fromYahooFallback(nowMs: number, priorWarnings: FxWarning[]): Promise<LiveFxPayload> {
  const started = Date.now();
  const { quotes, usdDayRange, rangeIssue } = await fetchYahooSpark(["KRW=X", "EURKRW=X", "JPYKRW=X", "CNYKRW=X"]);
  const usd = quotes.find((q) => q.code === "FX_USDKRW");
  if (!usd) {
    throw new UpstreamError(
      "yahoo",
      "SCHEMA_CHANGED",
      rangeIssue || "KRW=X quote missing",
      null,
      Date.now() - started,
    );
  }
  const warnings: FxWarning[] = priorWarnings.slice();
  if (!usdDayRange) {
    logUpstreamIssue(
      "yahoo",
      "SCHEMA_CHANGED",
      rangeIssue || "regularMarketDayLow/High missing or invalid",
      null,
      Date.now() - started,
    );
    warnings.push({ provider: "yahoo", reason: "SCHEMA_CHANGED" });
  }
  const payload: LiveFxPayload = {
    source: "yahoo",
    sourceLabel: "야후 파이낸스",
    asOf: usd.asOf,
    fetchedAt: new Date(nowMs).toISOString(),
    stale: isStale(usd.asOf, nowMs),
    cached: false,
    fallbackUsed: true,
    usdDayRange,
    quotes,
  };
  if (warnings.length) payload.warnings = warnings;
  return payload;
}

// ---------------------------------------------------------------- 3차: floatrates
async function fromFloatrates(nowMs: number, priorWarnings: FxWarning[]): Promise<LiveFxPayload> {
  const started = Date.now();
  const raw = await fetchJson("https://www.floatrates.com/daily/usd.json", "floatrates") as {
    krw?: { rate?: number | string; date?: string };
  };
  const rate = toNum(raw?.krw?.rate);
  if (rate === null) {
    throw new UpstreamError(
      "floatrates",
      "SCHEMA_CHANGED",
      raw && typeof raw === "object" ? "krw.rate missing or invalid" : "response is not object",
      null,
      Date.now() - started,
    );
  }
  const parsed = raw?.krw?.date ? Date.parse(raw.krw.date) : NaN;
  const asOf = Number.isNaN(parsed) ? new Date(nowMs).toISOString() : new Date(parsed).toISOString();
  const warnings: FxWarning[] = priorWarnings.slice();
  const payload: LiveFxPayload = {
    source: "floatrates",
    sourceLabel: "floatrates",
    asOf,
    fetchedAt: new Date(nowMs).toISOString(),
    stale: true,
    cached: false,
    fallbackUsed: true,
    usdDayRange: null,
    quotes: [{
      code: "FX_USDKRW",
      symbol: "USD",
      name: "미국 USD",
      group: "major",
      rate: round2(rate),
      change: null,
      changePct: null,
      unit: 1,
      asOf,
    }],
  };
  if (warnings.length) payload.warnings = warnings;
  return payload;
}

async function buildPayload(nowMs: number): Promise<LiveFxPayload> {
  const steps: Array<{ provider: "naver" | "yahoo" | "floatrates"; run: (prior: FxWarning[]) => Promise<LiveFxPayload> }> = [
    { provider: "naver", run: () => fromNaverAndYahooRange(nowMs) },
    { provider: "yahoo", run: (prior) => fromYahooFallback(nowMs, prior) },
    { provider: "floatrates", run: (prior) => fromFloatrates(nowMs, prior) },
  ];
  const errors: UpstreamErrorDetail[] = [];
  let priorWarnings: FxWarning[] = [];

  for (const step of steps) {
    const started = Date.now();
    try {
      return await step.run(priorWarnings);
    } catch (err) {
      const ue = normalizeUpstreamError(err, step.provider, Date.now() - started);
      logUpstreamIssue(ue.provider || step.provider, ue.reason, ue.detail, ue.httpStatus, ue.durationMs ?? (Date.now() - started));
      errors.push({ provider: step.provider, reason: ue.reason, detail: ue.detail });
      priorWarnings = priorWarnings.concat([{ provider: step.provider, reason: ue.reason }]);
    }
  }
  throw new UpstreamUnavailableError(errors);
}

Deno.serve(async (req: Request) => {
  const origin = req.headers.get("Origin");

  // 허용 목록 밖의 브라우저 Origin 은 CORS 헤더 없이 거부한다(비브라우저 요청은 Origin 이 없다).
  if (origin && !ALLOWED_ORIGINS.has(origin)) {
    return jsonResponse({ error: "ORIGIN_NOT_ALLOWED" }, 403, origin);
  }
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(origin) });
  }
  if (req.method !== "GET") {
    return jsonResponse({ error: "METHOD_NOT_ALLOWED" }, 405, origin, { "Cache-Control": "no-store" });
  }

  const nowMs = Date.now();
  if (cache && cache.expiresAt > nowMs) {
    return jsonResponse({ ...cache.payload, cached: true }, 200, origin, { "Cache-Control": "private, max-age=120" });
  }

  try {
    if (!inflight) {
      inflight = buildPayload(nowMs).then((payload) => {
        cache = { payload, expiresAt: Date.now() + CACHE_TTL_MS };
        return payload;
      }).finally(() => {
        inflight = null;
      });
    }
    const payload = await inflight;
    return jsonResponse(payload, 200, origin, { "Cache-Control": "private, max-age=120" });
  } catch (err) {
    let errors: UpstreamErrorDetail[];
    if (err instanceof UpstreamUnavailableError) {
      errors = err.errors;
    } else {
      const ue = normalizeUpstreamError(err, "proxy", 0);
      logUpstreamIssue(ue.provider, ue.reason, ue.detail, ue.httpStatus, ue.durationMs ?? 0);
      errors = [{ provider: "proxy", reason: ue.reason, detail: ue.detail }];
    }
    return jsonResponse({
      error: "UPSTREAM_UNAVAILABLE",
      message: "모든 환율 소스를 불러오지 못했습니다.",
      tried: errors.map((e) => e.provider),
      errors,
    }, 502, origin, { "Cache-Control": "no-store" });
  }
});
