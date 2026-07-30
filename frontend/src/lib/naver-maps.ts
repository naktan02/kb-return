"use client";

/**
 * NAVER Maps SDK의 필요한 표면만 타입으로 선언하고 스크립트를 한 번만 적재한다.
 * 동시에 여러 지도 컴포넌트가 요청해도 같은 Promise를 공유하며 인증 실패는
 * 전역 이벤트로 전달해 정적 지도 폴백을 즉시 활성화한다.
 */
declare global {
  interface Window {
    naver?: { maps?: NaverMapsApi };
    navermap_authFailure?: () => void;
  }
}

export type NaverLatLng = {
  lat: () => number;
  lng: () => number;
};

export type NaverMapsApi = {
  Map: new (element: HTMLElement, options: Record<string, unknown>) => NaverMap;
  LatLng: new (lat: number, lng: number) => NaverLatLng;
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
  getZoom: () => number;
  getCenter: () => NaverLatLng;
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
  // 브라우저 지도 키는 공개 Client ID만 허용한다. Client Secret은 서버 프록시의
  // 환경변수에서만 읽으며 NEXT_PUBLIC 변수로 만들지 않는다.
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
  // 여러 컴포넌트가 동시에 진입해도 script 태그와 초기화 Promise는 하나만 쓴다.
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
      // NAVER가 호출하는 전역 콜백을 앱 이벤트로 바꾸면 이미 마운트된 지도도
      // 오류를 감지해 정적 이미지로 전환할 수 있다.
      authFailed = true;
      window.dispatchEvent(new Event(NAVER_MAP_AUTH_FAILURE_EVENT));
      fail("간편 지도로 전환했습니다.");
    };

    const existing = document.getElementById(scriptId) as HTMLScriptElement | null;
    if (existing) {
      // 이전 페이지가 삽입한 스크립트가 아직 로딩 중일 수 있어 새 태그를 만들지
      // 않고 load 이벤트에 합류한다.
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
