/** 한국 좌표 범위와 데스크톱 안내 판정의 경계값을 검증한다. */
import { describe, expect, it } from "vitest";
import {
  isLikelyDesktopBrowser,
  isUsableKoreaCoordinate,
  KB_HEADQUARTERS_LOCATION,
} from "./location";

describe("map location policy", () => {
  it("uses the verified KB headquarters coordinates as the fallback", () => {
    expect(KB_HEADQUARTERS_LOCATION).toMatchObject({
      address: "서울특별시 영등포구 국제금융로8길 26(여의도동)",
      lat: 37.5208718,
      lng: 126.9279072,
    });
  });

  it("recognizes desktop browsers without classifying mobile devices as PC", () => {
    expect(
      isLikelyDesktopBrowser(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        true,
      ),
    ).toBe(true);
    expect(
      isLikelyDesktopBrowser(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Mobile",
        true,
      ),
    ).toBe(false);
  });

  it("rejects missing and out-of-service-area coordinates", () => {
    expect(isUsableKoreaCoordinate(Number.NaN, 126.9)).toBe(false);
    expect(isUsableKoreaCoordinate(37.5, 0)).toBe(false);
    expect(isUsableKoreaCoordinate(37.5208718, 126.9279072)).toBe(true);
  });
});
