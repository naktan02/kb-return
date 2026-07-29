import { afterEach, describe, expect, it, vi } from "vitest";
import type { NaverMapsApi } from "./naver-maps";

afterEach(() => {
  document.getElementById("kbreturn-naver-maps-sdk")?.remove();
  delete window.naver;
  delete window.navermap_authFailure;
  vi.resetModules();
});

describe("Naver Maps SDK loader", () => {
  it("resolves from the script load event without a callback parameter", async () => {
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

    await expect(loading).resolves.toBe(maps);
  });

  it("reuses an SDK that is already available", async () => {
    const maps = {} as NaverMapsApi;
    window.naver = { maps };
    const { loadNaverMapsApi } = await import("./naver-maps");

    await expect(loadNaverMapsApi("public-client-id")).resolves.toBe(maps);
    expect(document.getElementById("kbreturn-naver-maps-sdk")).toBeNull();
  });
});
