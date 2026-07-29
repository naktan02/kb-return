"use client";

declare global {
  interface Window {
    naver?: { maps?: NaverMapsApi };
    navermap_authFailure?: () => void;
  }
}

export type NaverMapsApi = {
  Map: new (element: HTMLElement, options: Record<string, unknown>) => NaverMap;
  LatLng: new (lat: number, lng: number) => unknown;
  Marker: new (options: Record<string, unknown>) => NaverMarker;
  Event: {
    addListener: (
      target: unknown,
      eventName: string,
      listener: () => void,
    ) => unknown;
    removeListener: (listener: unknown) => void;
    trigger: (target: unknown, eventName: string) => void;
  };
  Position: { TOP_RIGHT: unknown };
};

export type NaverMap = {
  setCenter: (position: unknown) => void;
  setZoom: (zoom: number, effect?: boolean) => void;
  destroy: () => void;
};

export type NaverMarker = {
  setMap: (map: NaverMap | null) => void;
};

let pending: Promise<NaverMapsApi> | null = null;
let authFailed = false;

export const NAVER_MAP_AUTH_FAILURE_EVENT =
  "kbreturn:naver-map-auth-failure";

export function getNaverMapsClientId(): string | null {
  return process.env.NEXT_PUBLIC_NAVER_MAPS_CLIENT_ID?.trim() || null;
}

export function loadNaverMapsApi(clientId: string): Promise<NaverMapsApi> {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("네이버 지도는 브라우저에서만 실행됩니다."));
  }
  if (authFailed) {
    return Promise.reject(new Error("간편 지도로 전환했습니다."));
  }
  if (window.naver?.maps) return Promise.resolve(window.naver.maps);
  if (pending) return pending;

  pending = new Promise<NaverMapsApi>((resolve, reject) => {
    const scriptId = "kbreturn-naver-maps-sdk";
    let settled = false;
    let timeout = 0;

    const fail = (message: string) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timeout);
      pending = null;
      reject(new Error(message));
    };

    timeout = window.setTimeout(() => {
      fail("네이버 지도 연결 시간이 초과되었습니다.");
    }, 15_000);

    const finish = (maps: NaverMapsApi) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timeout);
      resolve(maps);
    };

    const finishFromWindow = () => {
      const maps = window.naver?.maps;
      if (maps) {
        finish(maps);
      } else {
        fail("네이버 지도 SDK 초기화에 실패했습니다.");
      }
    };

    window.navermap_authFailure = () => {
      authFailed = true;
      window.dispatchEvent(new Event(NAVER_MAP_AUTH_FAILURE_EVENT));
      fail("간편 지도로 전환했습니다.");
    };

    const existing = document.getElementById(scriptId) as HTMLScriptElement | null;
    if (existing) {
      if (window.naver?.maps) {
        window.setTimeout(finishFromWindow, 450);
      } else {
        existing.addEventListener(
          "load",
          () => window.setTimeout(finishFromWindow, 450),
          { once: true },
        );
      }
      return;
    }

    const script = document.createElement("script");
    script.id = scriptId;
    script.async = true;
    script.src =
      "https://oapi.map.naver.com/openapi/v3/maps.js" +
      `?ncpKeyId=${encodeURIComponent(clientId)}`;
    script.addEventListener(
      "load",
      () => window.setTimeout(finishFromWindow, 450),
      { once: true },
    );
    script.addEventListener(
      "error",
      () => fail("네이버 지도 SDK를 불러오지 못했습니다."),
      { once: true },
    );
    document.head.appendChild(script);
  });

  return pending;
}
