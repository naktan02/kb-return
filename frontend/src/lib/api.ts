/**
 * 브라우저 세션 저장과 모든 백엔드 호출을 담당하는 단일 진입점이다.
 * 화면은 URL·Authorization 헤더·오류 응답 형식을 직접 다루지 않고 endpoints를 쓴다.
 */
import type {
  CardSummary,
  DemoSession,
  KbCardOptionsData,
  MerchantPlace,
  NavigatorData,
  OwnedPortfolioData,
  ReplayDetail,
  ReplayList,
  ScenarioCode,
} from "./types";

const TOKEN_KEY = "kbreturn.demo.token";
const USER_KEY = "kbreturn.demo.user";
const DATASET_VERSION_KEY = "kbreturn.demo.dataset-version";
const EXPIRES_AT_KEY = "kbreturn.demo.expires-at";
let sessionBootstrapPromise: Promise<DemoSession> | null = null;

export function getToken(): string | null {
  // 서버 렌더링 중에는 window가 없으므로 비로그인 상태로 취급한다.
  if (typeof window === "undefined") return null;
  const expiresAt = window.localStorage.getItem(EXPIRES_AT_KEY);
  if (expiresAt && Date.parse(expiresAt) <= Date.now() + 10_000) {
    clearSession();
    return null;
  }
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): DemoSession["user"] | null {
  if (typeof window === "undefined") return null;
  const value = window.localStorage.getItem(USER_KEY);
  return value ? (JSON.parse(value) as DemoSession["user"]) : null;
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
  window.localStorage.removeItem(DATASET_VERSION_KEY);
  window.localStorage.removeItem(EXPIRES_AT_KEY);
}

export async function startDemo(
  scenarioCode: ScenarioCode = "young_professional",
): Promise<DemoSession> {
  // 세션 생성 API는 아직 토큰이 없으므로 공통 api() 대신 직접 호출한다.
  const response = await fetch("/api/v1/demo/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario_code: scenarioCode }),
  });
  if (!response.ok) throw await apiError(response);
  const payload = (await response.json()) as DemoSession;
  window.localStorage.setItem(TOKEN_KEY, payload.access_token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(payload.user));
  window.localStorage.setItem(DATASET_VERSION_KEY, payload.dataset_version);
  window.localStorage.setItem(EXPIRES_AT_KEY, payload.expires_at);
  return payload;
}

export async function ensureDemoSession(): Promise<DemoSession | null> {
  // 워크스페이스 주소로 바로 들어오면 셸과 화면 데이터가 동시에 세션을 요청할
  // 수 있다. 진행 중인 한 요청을 공유해 서로 다른 합성 사용자가 생성되거나
  // 첫 데이터 요청이 인증보다 먼저 도착하는 경합을 막는다.
  if (getToken()) return null;
  if (!sessionBootstrapPromise) {
    sessionBootstrapPromise = startDemo();
  }
  try {
    return await sessionBootstrapPromise;
  } finally {
    sessionBootstrapPromise = null;
  }
}

async function apiError(response: Response): Promise<Error> {
  // RFC 7807 detail/title을 우선 사용한다. 인증 오류는 오래된 토큰을 즉시 지워
  // 다음 화면에서도 같은 실패 요청이 반복되지 않게 한다.
  const payload = await response.json().catch(() => ({}));
  const message =
    payload.detail ||
    payload.title ||
    `요청을 처리하지 못했습니다. (${response.status})`;
  if (response.status === 401) clearSession();
  return new Error(message);
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  // 각 화면이 Authorization과 JSON 헤더를 중복 구현하지 않게 이 경계에서 합친다.
  // 만료됐거나 이전 데이터셋에 속한 토큰은 서버가 401로 판정한다. 이 경우 현재
  // 요청에서 사용한 토큰만 폐기하고 새 세션으로 정확히 한 번 재시도한다.
  if (!getToken()) await ensureDemoSession();
  let token = getToken();

  const request = (accessToken: string | null) => {
    const headers = new Headers(options.headers);
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    return fetch(path, { ...options, headers });
  };

  let response = await request(token);
  if (response.status === 401) {
    // 다른 동시 요청이 이미 새 토큰을 저장했다면 그것까지 지우지 않는다.
    if (window.localStorage.getItem(TOKEN_KEY) === token) clearSession();
    await ensureDemoSession();
    token = getToken();
    response = await request(token);
  }
  if (!response.ok) throw await apiError(response);
  return (await response.json()) as T;
}

export const endpoints = {
  replays: (ym?: string) =>
    api<ReplayList>(`/api/v1/user/replays${ym ? `?ym=${ym}` : ""}`),
  replay: (id: string) => api<ReplayDetail>(`/api/v1/user/replays/${id}`),
  navigator: () => api<NavigatorData>("/api/v1/user/navigator"),
  ownedPortfolio: () => api<OwnedPortfolioData>("/api/v1/user/portfolio/optimization"),
  kbCardOptions: (months = 3) =>
    api<KbCardOptionsData>(`/api/v1/user/portfolio/kb-options?months=${months}`),
  places: (params?: {
    lat?: number;
    lng?: number;
    radiusM?: number;
    category?: string;
  }) => {
    // undefined와 'all'은 쿼리에서 빼 서버 기본값을 사용한다. 숫자는
    // URLSearchParams가 안전하게 인코딩하며 위치 원문 문자열은 보내지 않는다.
    const search = new URLSearchParams();
    if (params?.lat !== undefined) search.set("lat", String(params.lat));
    if (params?.lng !== undefined) search.set("lng", String(params.lng));
    if (params?.radiusM !== undefined) {
      search.set("radius_m", String(params.radiusM));
    }
    if (params?.category && params.category !== "all") {
      search.set("category", params.category);
    }
    const query = search.size ? `?${search.toString()}` : "";
    return (
    api<{
      center: { lat: number; lng: number };
      radius_m: number;
      items: MerchantPlace[];
      categories: Array<{ code: string; label: string; count: number }>;
      owned_card_count: number;
      map_provider: "NAVER_MAPS";
      public_data: {
        source: string;
        integrated_count: number;
        notice: string;
      };
      map_merchant_ledger: {
        integrated_count: number;
        connected: boolean;
      };
    }>(
      `/api/v1/user/merchant-map/places${query}`,
    )
    );
  },
  cards: () => api<{ items: CardSummary[] }>("/api/v1/user/cards"),
  card: (code: string) =>
    api<CardSummary & {
      rules: Array<{
        id: string;
        label: string;
        monthly_cap_krw: number;
        minimum_previous_spend_krw: number;
      }>;
      application_url: string;
      annual_projection: {
        estimated_benefit_krw: number;
        annual_fee_krw: number;
        net_benefit_krw: number;
        basis: string;
      } | null;
      break_even: {
        monthly_spend_krw: number;
        months_to_fee_recovery: number;
        message: string;
      } | null;
      application_bridge: {
        title: string;
        body: string;
        cta_label: string;
      };
    }>(`/api/v1/user/cards/${encodeURIComponent(code)}`),
};
