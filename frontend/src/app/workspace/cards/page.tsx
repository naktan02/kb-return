"use client";

/**
 * 서버 카탈로그에서 발급 가능한 KB국민카드를 탐색하는 화면이다.
 * CREDIT/CHECK 필터는 표시만 좁히며 카드 정책이나 추천 순위는 변경하지 않는다.
 */
import { CheckCircle2, Filter, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/app-shell";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { won } from "@/lib/format";

type FilterValue = "ALL" | "CREDIT" | "CHECK";
const CARD_BATCH_SIZE = 24;

export default function CardCatalogPage() {
  const router = useRouter();
  const [filter, setFilter] = useState<FilterValue>("ALL");
  const [visibleCount, setVisibleCount] = useState(CARD_BATCH_SIZE);
  const { data, loading, error, refresh } = useResource(endpoints.cards, []);
  const cards = useMemo(
    () =>
      data?.items.filter(
        (card) => filter === "ALL" || card.card_type === filter,
      ) ?? [],
    [data, filter],
  );

  return (
    <AppShell title="KB 카드 둘러보기" back action={<ShieldCheck size={20} />}>
      {loading && (
        <LoadingState label="KB Re:Turn이 카드 혜택을 확인하고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="catalogPage">
          <section className="catalogIntro">
            <span>나와 잘 맞는 카드 찾기</span>
            <h1>
              내게 맞는
              <strong>KB국민카드</strong>
            </h1>
            <p>자주 가는 곳에서 반가운 혜택을 주는 카드를 찾아볼까요?</p>
            <div>
              <CheckCircle2 size={17} />
              <span>마음에 드는 카드를 눌러 하나씩 만나 보세요</span>
            </div>
          </section>

          <div className="catalogFilters" aria-label="카드 구분 필터">
            <Filter size={16} aria-hidden="true" />
            {(
              [
                ["ALL", "전체"],
                ["CREDIT", "신용"],
                ["CHECK", "체크"],
              ] as const
            ).map(([value, label]) => (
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
                {label}
              </button>
            ))}
          </div>

          <section className="catalogList">
            {cards.slice(0, visibleCount).map((card, index) => (
              <button
                type="button"
                key={card.code}
                onClick={() =>
                  router.push(`/workspace/cards/${encodeURIComponent(card.code)}`)
                }
              >
                <span className="catalogRank">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <CardVisual
                  name={card.name}
                  code={card.code}
                  accent={card.accent}
                  imageUrl={card.image_url}
                  size="small"
                />
                <div className="catalogCardCopy">
                  <small>
                    {card.card_type === "CREDIT" ? "신용" : "체크"} ·{" "}
                    {card.tags.slice(0, 2).join(" · ")}
                  </small>
                  <strong>{card.name}</strong>
                  <span>
                    {card.annual_fee_krw === null
                      ? card.description
                      : card.annual_fee_krw > 0
                      ? `연회비 ${won(card.annual_fee_krw)}`
                      : "연회비 없음"}
                  </span>
                </div>
                <i className={card.recommendation_eligible ? "eligible" : ""}>
                  {card.calculation_ready
                    ? card.recommendation_eligible
                      ? "내 혜택 계산 가능"
                      : "상품 정보 확인"
                    : "혜택 확인"}
                </i>
              </button>
            ))}
          </section>
          {visibleCount < cards.length && (
            <button
              type="button"
              className="catalogMore"
              onClick={() =>
                setVisibleCount((current) => current + CARD_BATCH_SIZE)
              }
            >
              다른 카드도 만나 보기
            </button>
          )}
        </div>
      )}
    </AppShell>
  );
}
