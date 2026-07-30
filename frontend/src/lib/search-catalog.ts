import type { CardSummary } from "./types";

export const SEARCH_KEYWORDS = [
  "커피",
  "대중교통",
  "KB Pay",
  "쇼핑",
  "여행",
  "구독",
] as const;

export function normalizeSearchTerm(value: string): string {
  return value.trim().toLocaleLowerCase("ko-KR");
}

export function findCardCandidates(
  cards: CardSummary[],
  query: string,
  limit = 6,
): CardSummary[] {
  const normalized = normalizeSearchTerm(query);
  if (!normalized) return cards.filter((card) => card.recommendation_eligible).slice(0, limit);

  return cards
    .filter((card) => {
      const searchable = [
        card.name,
        card.description,
        card.card_type === "CREDIT" ? "신용카드" : "체크카드",
        ...card.tags,
      ]
        .join(" ")
        .toLocaleLowerCase("ko-KR");
      return searchable.includes(normalized);
    })
    .slice(0, limit);
}

export function relatedSearchTerms(
  cards: CardSummary[],
  query: string,
  limit = 5,
): string[] {
  const normalized = normalizeSearchTerm(query);
  if (!normalized) return [...SEARCH_KEYWORDS].slice(0, limit);

  const cardTags = findCardCandidates(cards, query, 8).flatMap((card) => card.tags);
  return [...new Set([...cardTags, ...SEARCH_KEYWORDS])]
    .filter((term) => !term.toLocaleLowerCase("ko-KR").includes(normalized))
    .slice(0, limit);
}
