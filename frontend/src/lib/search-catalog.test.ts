import { describe, expect, it } from "vitest";
import type { CardSummary } from "./types";
import {
  findCardCandidates,
  normalizeSearchTerm,
  relatedSearchTerms,
} from "./search-catalog";

const common = {
  official_product_code: null,
  annual_fee_krw: null,
  accent: "#ffbc00",
  policy_version: "1",
  source_url: "https://example.com/policy",
  application_url: "https://example.com/product",
  source_checked_at: "2026-07-29",
  source_sha256: null,
  image_url: null,
  calculation_ready: true,
  recommendation_eligible: true,
} as const;

const cards: CardSummary[] = [
  {
    ...common,
    code: "coffee",
    name: "커피 체크카드",
    card_type: "CHECK",
    description: "카페 결제 혜택",
    tags: ["커피", "KB Pay"],
    search_terms: ["스타벅스", "커피빈 10% 할인"],
  },
  {
    ...common,
    code: "movie",
    name: "플레이 체크카드",
    card_type: "CHECK",
    description: "게임·공연·영화와 일상 소비",
    tags: ["게임", "문화"],
    search_terms: ["CGV", "영화 10% 할인"],
  },
  {
    ...common,
    code: "travel",
    name: "트래블 카드",
    card_type: "CREDIT",
    annual_fee_krw: 20_000,
    description: "여행과 해외 결제",
    accent: "#262626",
    tags: ["여행"],
    search_terms: ["항공", "해외"],
  },
];

describe("search catalog", () => {
  it("normalizes whitespace, unicode width, and case", () => {
    expect(normalizeSearchTerm("  KB   PAY ")).toBe("kb pay");
    expect(normalizeSearchTerm("ＣＧＶ")).toBe("cgv");
  });

  it("finds candidates from card names, descriptions, and tags", () => {
    expect(findCardCandidates(cards, "카페").map((card) => card.code)).toEqual(["coffee"]);
    expect(findCardCandidates(cards, "신용카드").map((card) => card.code)).toEqual(["travel"]);
  });

  it("finds cards by a merchant explicitly named in a policy rule", () => {
    expect(findCardCandidates(cards, "스타벅스").map((card) => card.code)).toContain("coffee");
    expect(findCardCandidates(cards, "cgv").map((card) => card.code)).toContain("movie");
  });

  it("connects a merchant branch name to cards indexed only by industry", () => {
    const industryOnlyCard: CardSummary = {
      ...common,
      code: "cafe-industry",
      name: "생활 할인 카드",
      card_type: "CREDIT",
      description: "일상 영역 할인",
      tags: ["생활"],
      search_terms: ["cafe"],
    };

    expect(
      findCardCandidates([industryOnlyCard], "스타벅스 강남R점").map(
        (card) => card.code,
      ),
    ).toEqual(["cafe-industry"]);

    expect(
      findCardCandidates([industryOnlyCard, ...cards], "스타벅스 강남R점")[0]
        .code,
    ).toBe("coffee");
  });

  it("builds related searches without repeating the current query", () => {
    expect(relatedSearchTerms(cards, "커피")).toContain("KB Pay");
    expect(relatedSearchTerms(cards, "커피")).not.toContain("커피");
  });
});
