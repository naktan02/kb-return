/** 소개 장면 열 종의 카드 이미지·금액·지도 위치 데이터가 완결됐는지 검증한다. */
import { describe, expect, it } from "vitest";
import { LANDING_BENEFIT_SCENARIOS } from "./landing-benefit-scenarios";

describe("landing benefit scenarios", () => {
  it("provides ten distinct rotating examples", () => {
    expect(LANDING_BENEFIT_SCENARIOS).toHaveLength(10);
    expect(new Set(LANDING_BENEFIT_SCENARIOS.map((item) => item.id)).size).toBe(
      10,
    );
  });

  it("uses only KB recommendation products and positive ledger comparisons", () => {
    for (const scenario of LANDING_BENEFIT_SCENARIOS) {
      expect(scenario.cardCode.startsWith("KB-")).toBe(true);
      expect(scenario.kbBenefitKrw).toBeGreaterThan(
        scenario.actualBenefitKrw,
      );
      expect(scenario.amountKrw).toBeGreaterThan(0);
      expect(scenario.benefitCondition).toContain("기준");
      expect(scenario.benefitCondition).not.toContain("적용했습니다");
    }
  });

  it("keeps every animated map point inside the safe illustration area", () => {
    for (const scenario of LANDING_BENEFIT_SCENARIOS) {
      expect(scenario.mapX).toBeGreaterThanOrEqual(15);
      expect(scenario.mapX).toBeLessThanOrEqual(85);
      expect(scenario.mapY).toBeGreaterThanOrEqual(15);
      expect(scenario.mapY).toBeLessThanOrEqual(82);
    }
  });
});
