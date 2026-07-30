import { describe, expect, it } from "vitest";
import {
  cohortEncouragement,
  normalizeCohortPercentile,
} from "./cohort-ranking";

describe("cohort ranking", () => {
  it("keeps the displayed percentile in a meaningful range", () => {
    expect(normalizeCohortPercentile(0)).toBe(1);
    expect(normalizeCohortPercentile(17.4)).toBe(17);
    expect(normalizeCohortPercentile(120)).toBe(99);
    expect(normalizeCohortPercentile(undefined)).toBe(50);
  });

  it("uses a lighter encouragement as the rank improves", () => {
    expect(cohortEncouragement(8)).toContain("야무지게");
    expect(cohortEncouragement(22)).toContain("뛰어나요");
    expect(cohortEncouragement(65)).toContain("다음 혜택");
  });
});
