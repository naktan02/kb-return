import type { CardSummary } from "./types";

export const SEARCH_KEYWORDS = [
  "스타벅스",
  "CGV",
  "커피",
  "대중교통",
  "KB Pay",
  "쇼핑",
] as const;

/**
 * 고객이 자주 입력하는 상호를 카드 정책의 업종 표현으로 연결합니다.
 * 실제 상품 응답에 포함된 가맹점명은 search_terms에서 직접 검색하고,
 * 이 표는 상품 설명에 상호가 생략된 경우를 보완하는 용도로만 사용합니다.
 */
const MERCHANT_SEARCH_ALIASES: Readonly<Record<string, readonly string[]>> = {
  스타벅스: ["커피", "카페", "cafe"],
  커피빈: ["커피", "카페", "cafe"],
  투썸플레이스: ["커피", "카페", "cafe"],
  메가커피: ["커피", "카페", "cafe"],
  cgv: ["영화", "문화", "여가", "movie", "leisure"],
  롯데시네마: ["영화", "문화", "여가", "movie", "leisure"],
  메가박스: ["영화", "문화", "여가", "movie", "leisure"],
  배달의민족: ["배달", "음식", "delivery", "food"],
  요기요: ["배달", "음식", "delivery", "food"],
  쿠팡이츠: ["배달", "음식", "delivery", "food"],
  gs25: ["편의점", "convenience"],
  cu: ["편의점", "convenience"],
  세븐일레븐: ["편의점", "convenience"],
  쿠팡: ["온라인쇼핑", "쇼핑", "online_shopping"],
  네이버쇼핑: ["온라인쇼핑", "쇼핑", "online_shopping"],
  넷플릭스: ["구독", "ott", "subscription"],
  유튜브프리미엄: ["구독", "ott", "subscription"],
  디즈니플러스: ["구독", "ott", "subscription"],
  올리브영: ["뷰티", "생활", "beauty"],
};

export function normalizeSearchTerm(value: string): string {
  return value.normalize("NFKC").trim().toLocaleLowerCase("ko-KR").replace(/\s+/g, " ");
}

function compactSearchTerm(value: string): string {
  return normalizeSearchTerm(value).replace(/[\s·:_-]+/g, "");
}

function expandedSearchTerms(query: string): string[] {
  const normalized = normalizeSearchTerm(query);
  const compact = compactSearchTerm(query);
  const matchedMerchants = Object.entries(MERCHANT_SEARCH_ALIASES).filter(
    ([merchant]) => merchant.includes(compact) || compact.includes(merchant),
  );
  const merchantNames = matchedMerchants.map(([merchant]) => merchant);
  const aliases = matchedMerchants.flatMap(([, terms]) => terms);
  return [
    ...new Set([
      normalized,
      compact,
      ...merchantNames.map(normalizeSearchTerm),
      ...aliases.map(normalizeSearchTerm),
    ]),
  ].filter(Boolean);
}

export function findCardCandidates(
  cards: CardSummary[],
  query: string,
  limit = 6,
): CardSummary[] {
  const normalized = normalizeSearchTerm(query);
  if (!normalized) return cards.filter((card) => card.recommendation_eligible).slice(0, limit);

  const searchTerms = expandedSearchTerms(query);
  const compactQuery = compactSearchTerm(query);
  return cards
    .map((card, catalogOrder) => {
      const fields = [
        card.name,
        card.description,
        card.card_type === "CREDIT" ? "신용카드" : "체크카드",
        ...card.tags,
        ...card.search_terms,
      ].map(normalizeSearchTerm);
      const searchable = fields.join(" ");
      const compactSearchable = compactSearchTerm(searchable);
      const directMatch =
        searchable.includes(normalized) ||
        (compactQuery.length > 0 && compactSearchable.includes(compactQuery));
      const aliasMatches = searchTerms.filter(
        (term) => searchable.includes(term) || compactSearchable.includes(compactSearchTerm(term)),
      ).length;
      return {
        card,
        catalogOrder,
        score: directMatch ? 100 + aliasMatches : aliasMatches,
      };
    })
    .filter(({ score }) => score > 0)
    .sort((left, right) => right.score - left.score || left.catalogOrder - right.catalogOrder)
    .slice(0, limit)
    .map(({ card }) => card);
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
    .filter((term) => !normalizeSearchTerm(term).includes(normalized))
    .slice(0, limit);
}
