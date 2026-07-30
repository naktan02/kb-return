import { describe, expect, it } from "vitest";
import type { CardSummary } from "./types";
import {
  findCardCandidates,
  normalizeSearchTerm,
  relatedSearchTerms,
} from "./search-catalog";

const cards: CardSummary[] = [
  {
    code: "coffee",
    official_product_code: null,
    name: "커피 체크카드",
    card_type: "CHECK",
    annual_fee_krw: null,
    description: "카페 결제 혜택",
    accent: "#ffbc00",
    tags: ["커피", "KB Pay"],
    policy_version: "1",
    source_url: "https://example.com",
    source_checked_at: "2026-07-29",
    source_sha256: null,
    image_url: null,
    calculation_ready: true,
    recommendation_eligible: true,
  },
  {
    code: "travel",
    official_product_code: null,
    name: "트래블 카드",
    card_type: "CREDIT",
    annual_fee_krw: 20_000,
    description: "여행과 해외 결제",
    accent: "#262626",
    tags: ["여행"],
    policy_version: "1",
    source_url: "https://example.com",
    source_checked_at: "2026-07-29",
    source_sha256: null,
    image_url: null,
    calculation_ready: true,
    recommendation_eligible: true,
  },
];

describe("search catalog", () => {
  it("normalizes whitespace and case", () => {
    expect(normalizeSearchTerm("  KB PAY ")).toBe("kb pay");
  });

  it("finds candidates from card names, descriptions, and tags", () => {
    expect(findCardCandidates(cards, "카페").map((card) => card.code)).toEqual([
      "coffee",
    ]);
    expect(findCardCandidates(cards, "신용카드").map((card) => card.code)).toEqual([
      "travel",
    ]);
  });

  it("builds related searches without repeating the current query", () => {
    expect(relatedSearchTerms(cards, "커피")).toContain("KB Pay");
    expect(relatedSearchTerms(cards, "커피")).not.toContain("커피");
  });
});
