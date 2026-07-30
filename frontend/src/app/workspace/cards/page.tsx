"use client";

/** 카드 상품 탐색과 개인 소비 기반 추천을 한 화면에서 전환한다. */
import { ArrowRight, Filter, Plus, Replace, ShieldCheck, Sparkles } from "lucide-react";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { won } from "@/lib/format";

type FilterValue = "ALL" | "CREDIT" | "CHECK";
type ViewMode = "PERSONAL" | "CATALOG";
type StrategyMode = "ADD_ON" | "REPLACEMENT";

const CARD_BATCH_SIZE = 24;

const CATEGORY_LABELS: Record<string, string> = {
  cafe: "카페",
  convenience: "편의점",
  bakery: "베이커리",
  delivery: "배달",
  food: "음식점",
  grocery: "마트",
  healthcare: "병원·약국",
  beauty: "뷰티",
  gas: "주유",
  education: "교육",
  accommodation: "숙박",
  leisure: "레저",
  telecom: "통신",
  culture: "문화",
  shopping: "쇼핑",
  online_shopping: "온라인 쇼핑",
  subscription: "구독",
  app_store: "앱스토어",
  overseas: "해외 결제",
  travel: "여행",
  transit: "교통",
  parking: "주차",
  local: "지역 가맹점",
};

function categoryLabel(category: string | undefined) {
  return CATEGORY_LABELS[category ?? ""] ?? "생활 결제";
}

export default function CardCatalogPage() {
  return (
    <Suspense fallback={<AppShell title="KB 카드" back action={<ShieldCheck size={20} />}><LoadingState label="카드 화면을 불러오고 있어요" /></AppShell>}>
      <CardCatalogContent />
    </Suspense>
  );
}

function CardCatalogContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [view, setView] = useState<ViewMode>("PERSONAL");
  const [strategy, setStrategy] = useState<StrategyMode>("ADD_ON");
  const [filter, setFilter] = useState<FilterValue>("ALL");
  const [visibleCount, setVisibleCount] = useState(CARD_BATCH_SIZE);
  const { data, loading, error, refresh } = useResource(endpoints.cards, []);
  const { data: simulation } = useResource(endpoints.kbCardOptions, []);
  const searchTerm = (searchParams.get("q") ?? "").trim().toLocaleLowerCase("ko-KR");
  useEffect(() => {
    if (searchTerm || searchParams.get("tab") === "catalog") setView("CATALOG");
  }, [searchParams, searchTerm]);
  const cards = useMemo(
    () => data?.items.filter((card) => {
      const matchesType = filter === "ALL" || card.card_type === filter;
      const searchable = `${card.name} ${card.description} ${card.tags.join(" ")}`.toLocaleLowerCase("ko-KR");
      return matchesType && (!searchTerm || searchable.includes(searchTerm));
    }) ?? [],
    [data, filter, searchTerm],
  );
  const cardNames = useMemo(
    () => new Map(data?.items.map((card) => [card.code, card.name]) ?? []),
    [data],
  );
  const options = strategy === "ADD_ON"
    ? simulation?.add_on_top5 ?? []
    : simulation?.replacement_top5 ?? [];
  const topOption = options[0];
  const additionalBenefit = Math.max(0, topOption?.additional_benefit_krw ?? 0);
  const periodCount = Math.max(simulation?.available_periods.length ?? 0, 1);
  const primaryCard = simulation?.primary_used_card;
  const primaryCardSummary = primaryCard?.card_product_code
    ? data?.items.find((card) => card.code === primaryCard.card_product_code)
    : undefined;
  const primaryCategory = primaryCard?.categories[0];
  const primaryMonthlyAmount = Math.round((primaryCard?.amount_krw ?? 0) / periodCount);
  const featuredCard = topOption
    ? data?.items.find((card) => card.code === topOption.card_code)
    : undefined;
  const movedCategory = topOption?.moved_categories?.[0];
  const movedMonthlyAmount = Math.round((movedCategory?.amount_krw ?? 0) / periodCount);

  return (
    <AppShell title="KB 카드" back action={<ShieldCheck size={20} />}>
      {loading && <LoadingState label="KB Re:Turn이 카드 혜택을 확인하고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="catalogPage">
          <div className="catalogViewTabs" role="tablist" aria-label="카드 화면">
            <button
              type="button"
              role="tab"
              aria-selected={view === "PERSONAL"}
              onClick={() => setView("PERSONAL")}
            >
              내 소비 추천
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === "CATALOG"}
              onClick={() => setView("CATALOG")}
            >
              전체 카드
            </button>
          </div>

          {view === "PERSONAL" ? (
            simulation ? (
              <div className="catalogRecommendation">
                <section className="catalogRecommendationHero">
                  <div>
                    <span><Sparkles size={15} /> 내 소비 기준 추천</span>
                    <h1>
                      {additionalBenefit > 0 ? "카드 사용을 바꾸면" : "지금 카드 조합도"}
                      <strong>{additionalBenefit > 0 ? `${won(additionalBenefit)} 더 챙길 수 있어요` : "잘 사용하고 있어요"}</strong>
                    </h1>
                    <p>최근 {simulation.available_periods.join(" · ")} 결제를 기준으로 계산했어요.</p>
                  </div>
                  <StarFriend friend="kiki" pose={additionalBenefit > 50_000 ? 1 : 0} motion="action" className="catalogRecommendationCoach" />
                </section>

                {primaryCard && (
                  <section className="catalogCurrentCardDiagnosis" aria-label="현재 카드 사용 진단">
                    <div className="catalogDiagnosisHead">
                      <span>현재 카드 사용 진단</span>
                      <small>최근 {periodCount}개월 기준</small>
                    </div>
                    <div className="catalogDiagnosisBody">
                      {primaryCardSummary ? (
                        <CardVisual
                          name={primaryCard.display_name}
                          code={primaryCardSummary.code}
                          imageUrl={primaryCardSummary.image_url}
                          accent={primaryCardSummary.accent}
                        />
                      ) : (
                        <div className="catalogExternalCardVisual" aria-label={`${primaryCard.display_name} 카드`}>
                          <span>보유 카드</span>
                          <strong>{primaryCard.display_name}</strong>
                        </div>
                      )}
                      <div>
                        <span>주사용 카드</span>
                        <strong>{primaryCard.display_name}</strong>
                        <p>최근 {periodCount}개월 {won(primaryCard.amount_krw)} 결제 · 월 평균 {won(primaryMonthlyAmount)}</p>
                        {primaryCategory && (
                          <b>{categoryLabel(primaryCategory.category)} 결제가 가장 많아요 · 월 평균 {won(Math.round(primaryCategory.amount_krw / periodCount))}</b>
                        )}
                      </div>
                    </div>
                  </section>
                )}

                <section className="catalogRecommendationTotals" aria-label="최근 소비 혜택 비교">
                  <article>
                    <span>최근 3개월 실제 수혜</span>
                    <strong>{won(simulation.current_usage.total_benefit_krw)}</strong>
                  </article>
                  <article>
                    <span>{strategy === "ADD_ON" ? "추가 발급 후 예상" : "교체 후 예상"}</span>
                    <strong>{won(topOption?.total_benefit_krw ?? simulation.current_usage.total_benefit_krw)}</strong>
                  </article>
                </section>

                <section className="catalogRecommendationResults">
                  <div className="catalogRecommendationHead">
                    <div>
                      <span>추천 방식</span>
                      <h2>{strategy === "ADD_ON" ? "추가 발급 추천" : "교체 추천"}</h2>
                    </div>
                    <div className="catalogStrategyTabs" role="tablist" aria-label="추천 방식">
                      <button type="button" role="tab" aria-selected={strategy === "ADD_ON"} onClick={() => setStrategy("ADD_ON")}>
                        <Plus size={14} /> 추가 발급
                      </button>
                      <button type="button" role="tab" aria-selected={strategy === "REPLACEMENT"} onClick={() => setStrategy("REPLACEMENT")}>
                        <Replace size={14} /> 교체
                      </button>
                    </div>
                  </div>

                  <div className="catalogRecommendationOptions">
                    {topOption && featuredCard && (
                      <button
                        type="button"
                        className="catalogFeaturedRecommendation"
                        onClick={() => router.push(`/workspace/cards/${encodeURIComponent(topOption.card_code)}`)}
                      >
                        <CardVisual
                          name={featuredCard.name}
                          code={featuredCard.code}
                          imageUrl={featuredCard.image_url}
                          accent={featuredCard.accent}
                        />
                        <div>
                          <span>{strategy === "ADD_ON" ? "새 카드로 분리할 결제" : "교체할 주사용 카드"}</span>
                          <strong>{featuredCard.name}</strong>
                          <p>
                            {strategy === "ADD_ON"
                              ? movedCategory
                                ? `${categoryLabel(movedCategory.category)} 결제 월 평균 ${won(movedMonthlyAmount)}을 이 카드로 분리하세요. ${primaryCard?.display_name ?? "현재 카드"}는 그대로 유지합니다.`
                                : "현재 카드 조합을 유지하는 편이 이번 기간에는 더 유리해요."
                              : `${primaryCard?.display_name ?? "현재 사용 카드"}의 월 평균 ${won(primaryMonthlyAmount)} 결제를 이 카드로 교체해 비교했어요.`}
                          </p>
                          <b>{topOption.additional_benefit_krw > 0 ? `3개월 ${won(topOption.additional_benefit_krw)} 더 받을 수 있어요` : "현재 카드 조합 유지 권장"}</b>
                        </div>
                        <ArrowRight size={18} />
                      </button>
                    )}
                    {options.slice(1, 3).map((option, index) => (
                      <button
                        type="button"
                        key={option.card_code}
                        onClick={() => router.push(`/workspace/cards/${encodeURIComponent(option.card_code)}`)}
                      >
                        <span>{String(index + 2).padStart(2, "0")}</span>
                        <div>
                          <strong>{cardNames.get(option.card_code) ?? option.card_code}</strong>
                          <small>
                            {strategy === "ADD_ON"
                              ? "서브 카드로 추가"
                              : `${option.replaces_card?.display_name ?? "현재 사용 카드"} → ${cardNames.get(option.card_code) ?? option.card_code}`}
                          </small>
                        </div>
                        <aside>
                          <strong>{option.additional_benefit_krw > 0 ? `+${won(option.additional_benefit_krw)}` : "현재 조합 유지"}</strong>
                        </aside>
                        <ArrowRight size={17} />
                      </button>
                    ))}
                  </div>
                </section>

                <p className="catalogRecommendationNotice">
                  타 카드사는 실제 받은 혜택을 기준으로 비교합니다. 해당 카드사의 실적·약관 변화는 다음 단계에서 재계산합니다.
                </p>
              </div>
            ) : (
              <LoadingState label="최근 소비를 카드별로 비교하고 있어요" />
            )
          ) : (
            <>
              <section className="catalogIntro">
                <span>KB국민카드 둘러보기</span>
                <h1>모든 KB국민카드를<br /><strong>직접 찾아보세요</strong></h1>
                <p>{searchTerm ? `“${searchParams.get("q")}” 검색 결과예요.` : "카드 종류와 혜택을 비교하며 원하는 상품을 탐색할 수 있어요."}</p>
              </section>

              <div className="catalogFilters" aria-label="카드 구분 필터">
                <Filter size={16} aria-hidden="true" />
                {(["ALL", "CREDIT", "CHECK"] as const).map((value) => (
                  <button
                    key={value}
                    type="button"
                    className={filter === value ? "active" : ""}
                    onClick={() => {
                      setFilter(value);
                      setVisibleCount(CARD_BATCH_SIZE);
                    }}
                    aria-pressed={filter === value}
                  >
                    {value === "ALL" ? "전체" : value === "CREDIT" ? "신용" : "체크"}
                  </button>
                ))}
              </div>

              <section className="catalogList">
                {cards.slice(0, visibleCount).map((card, index) => (
                  <button type="button" key={card.code} onClick={() => router.push(`/workspace/cards/${encodeURIComponent(card.code)}`)}>
                    <span className="catalogRank">{String(index + 1).padStart(2, "0")}</span>
                    <CardVisual name={card.name} code={card.code} accent={card.accent} imageUrl={card.image_url} size="small" />
                    <div className="catalogCardCopy">
                      <small>{card.card_type === "CREDIT" ? "신용" : "체크"} · {card.tags.slice(0, 2).join(" · ")}</small>
                      <strong>{card.name}</strong>
                      <span>{card.annual_fee_krw === null ? card.description : card.annual_fee_krw > 0 ? `연회비 ${won(card.annual_fee_krw)}` : "연회비 없음"}</span>
                    </div>
                    <i className={card.recommendation_eligible ? "eligible" : ""}>{card.calculation_ready ? card.recommendation_eligible ? "내 혜택 계산 가능" : "상품 정보 확인" : "혜택 확인"}</i>
                  </button>
                ))}
                {cards.length === 0 && <p className="catalogEmpty">검색 결과가 없어요. 다른 카드명이나 혜택 분야로 찾아보세요.</p>}
              </section>
              {visibleCount < cards.length && (
                <button type="button" className="catalogMore" onClick={() => setVisibleCount((current) => current + CARD_BATCH_SIZE)}>
                  다른 카드도 만나 보기
                </button>
              )}
            </>
          )}
        </div>
      )}
    </AppShell>
  );
}
