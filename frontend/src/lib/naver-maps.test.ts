/** 지도 SDK 동시 적재, 인증 실패 이벤트, 재시도 가능한 초기화를 검증한다. */
import { afterEach, describe, expect, it, vi } from "vitest";
import type { NaverMapsApi } from "./naver-maps";

afterEach(() => {
  vi.useRealTimers();
  document.getElementById("kbreturn-naver-maps-sdk")?.remove();
  delete window.naver;
  delete window.navermap_authFailure;
  vi.resetModules();
});

describe("Naver Maps SDK loader", () => {
  it("resolves from the script load event without a callback parameter", async () => {
    vi.useFakeTimers();
    const { loadNaverMapsApi } = await import("./naver-maps");
    const loading = loadNaverMapsApi("public-client-id");
    const script = document.getElementById(
      "kbreturn-naver-maps-sdk",
    ) as HTMLScriptElement;
    const maps = {} as NaverMapsApi;

    expect(script.src).toContain("ncpKeyId=public-client-id");
    expect(script.src).not.toContain("callback=");

    window.naver = { maps };
    script.dispatchEvent(new Event("load"));
    await vi.advanceTimersByTimeAsync(450);

    await expect(loading).resolves.toBe(maps);
  });

  it("rejects before map construction when NAVER reports an auth failure", async () => {
    vi.useFakeTimers();
    const { loadNaverMapsApi, NAVER_MAP_AUTH_FAILURE_EVENT } = await import(
      "./naver-maps"
    );
    const onFailure = vi.fn();
    window.addEventListener(NAVER_MAP_AUTH_FAILURE_EVENT, onFailure);
    const loading = loadNaverMapsApi("public-client-id");
    const rejection = expect(loading).rejects.toThrow(
      "간편 지도로 전환했습니다.",
    );
    const script = document.getElementById(
      "kbreturn-naver-maps-sdk",
    ) as HTMLScriptElement;

    window.naver = { maps: {} as NaverMapsApi };
    script.dispatchEvent(new Event("load"));
    window.navermap_authFailure?.();
    await vi.advanceTimersByTimeAsync(450);

    await rejection;
    expect(onFailure).toHaveBeenCalledOnce();
    window.removeEventListener(NAVER_MAP_AUTH_FAILURE_EVENT, onFailure);
  });

  it("reuses an SDK that is already available", async () => {
    const maps = {} as NaverMapsApi;
    window.naver = { maps };
    const { loadNaverMapsApi } = await import("./naver-maps");

    await expect(loadNaverMapsApi("public-client-id")).resolves.toBe(maps);
    expect(document.getElementById("kbreturn-naver-maps-sdk")).toBeNull();
  });
});
