import type {
  CardSummary,
  DemoSession,
  MerchantPlace,
  NavigatorData,
  ReplayDetail,
  ReplayList,
  ScenarioCode,
} from "./types";

const TOKEN_KEY = "kbreturn.demo.token";
const USER_KEY = "kbreturn.demo.user";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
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
}

export async function startDemo(
  scenarioCode: ScenarioCode = "young_professional",
): Promise<DemoSession> {
  const response = await fetch("/api/v1/demo/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario_code: scenarioCode }),
  });
  if (!response.ok) throw await apiError(response);
  const payload = (await response.json()) as DemoSession;
  window.localStorage.setItem(TOKEN_KEY, payload.access_token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(payload.user));
  return payload;
}

async function apiError(response: Response): Promise<Error> {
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
  const token = getToken();
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) throw await apiError(response);
  return (await response.json()) as T;
}

export const endpoints = {
  replays: () => api<ReplayList>("/api/v1/user/replays"),
  replay: (id: string) => api<ReplayDetail>(`/api/v1/user/replays/${id}`),
  navigator: () => api<NavigatorData>("/api/v1/user/navigator"),
  places: (params?: {
    lat?: number;
    lng?: number;
    radiusM?: number;
    category?: string;
  }) => {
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
      };
    }>(`/api/v1/user/cards/${code}`),
};
