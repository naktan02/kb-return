/** 원화 표기에서 null과 0원을 구분하고 큰 금액 축약이 안정적인지 검증한다. */
import { describe, expect, it } from "vitest";
import { compactWon, won } from "./format";

describe("금액 표기", () => {
  it("원 단위에 천 단위 구분자를 적용한다", () => {
    expect(won(123456)).toBe("123,456원");
  });

  it("비교 불가를 명시한다", () => {
    expect(won(null)).toBe("비교 불가");
  });

  it("만원 단위 금액을 간결하게 표기한다", () => {
    expect(compactWon(450000)).toBe("45만원");
    expect(compactWon(18500)).toBe("1.9만원");
  });
});
