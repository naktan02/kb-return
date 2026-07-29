"use client";

/**
 * 보유 카드별 이번 달 이용금액과 다음 달 혜택 조건을 한 흐름으로 보여준다.
 * 막대 길이는 서버 금액의 비율만 시각화하며 한도·실적 금액을 화면에서 추정하지 않는다.
 */
import { ChevronRight, CircleCheck, Target } from "lucide-react";
import Link from "next/link";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { compactWon, won } from "@/lib/format";

export default function NavigatorPage() {
  const { data, loading, error, refresh } = useResource(endpoints.navigator, []);
  const featuredCard = data?.cards.reduce((nearest, card) =>
    card.remaining_to_tier_krw < nearest.remaining_to_tier_krw ? card : nearest,
  );
  const featuredProgress = featuredCard
    ? Math.min(
        100,
        (featuredCard.current_month_spend_krw /
          featuredCard.next_tier_spend_krw) *
          100,
      )
    : 0;
  const orderedCards = data
    ? [...data.cards].sort(
        (a, b) => a.remaining_to_tier_krw - b.remaining_to_tier_krw,
      )
    : [];

  return (
    <AppShell title="혜택 내비게이터" action={<Target size={20} />}>
      {loading && <LoadingState label="카드별 실적을 확인하고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="navigatorPage">
          <section className="navigatorLead">
            <span>7월 29일 기준</span>
            <h1>이번 달 카드 실적</h1>
            <p>다음 달 혜택을 위해 필요한 이용금액을 확인하세요.</p>
          </section>

          {featuredCard && (
            <section className="navigatorSummary">
              <div className="navigatorSummaryCopy">
                <span>조금만 더 이용하면</span>
                <strong>{won(featuredCard.remaining_to_tier_krw)}</strong>
                <h2>{featuredCard.card_name} 실적을 채워요</h2>
                <p>다음 달에도 혜택을 받을 수 있어요.</p>
              </div>
              <div className="navigatorSummaryMeter">
                <div>
                  <span>이번 달 이용금액</span>
                  <strong>
                    {compactWon(featuredCard.current_month_spend_krw)} /{" "}
                    {compactWon(featuredCard.next_tier_spend_krw)}
                  </strong>
                </div>
                <i>
                  <b style={{ width: `${featuredProgress}%` }} />
                </i>
                <small>{Math.round(featuredProgress)}% 달성</small>
              </div>
              <StarFriend
                friend="kiki"
                pose={1}
                motion="action"
                className="navigatorFriend"
              />
            </section>
          )}

          <div className="navigatorSectionHeading">
            <div>
              <span>보유 카드</span>
              <h2>{data.cards.length}장의 실적 현황</h2>
            </div>
            <p>이번 달 실적이 적게 남은 카드부터 보여드려요.</p>
          </div>

          <div className="navigatorCardList">
            {orderedCards.map((card) => {
              const performance =
                (card.current_month_spend_krw / card.next_tier_spend_krw) *
                100;
              return (
                <article className="navigatorCard" key={card.card_code}>
                  <Link
                    className="navigatorCardHead"
                    href={`/workspace/cards/${card.card_code}`}
                    aria-label={`${card.card_name} 자세히 보기`}
                  >
                    <CardVisual
                      name={card.card_name}
                      code={card.card_code}
                      accent={card.accent}
                      size="small"
                    />
                    <div>
                      <span>보유 카드</span>
                      <h2>{card.card_name}</h2>
                    </div>
                    <div className="navigatorRemaining">
                      <span>조금만 더</span>
                      <strong>{won(card.remaining_to_tier_krw)}</strong>
                    </div>
                    <ChevronRight size={19} />
                  </Link>

                  <div className="performanceMeter">
                    <div className="meterLabel">
                      <span>이번 달 실적</span>
                      <strong>
                        {compactWon(card.current_month_spend_krw)} /{" "}
                        {compactWon(card.next_tier_spend_krw)}
                      </strong>
                    </div>
                    <div className="meterTrack">
                      <i style={{ width: `${Math.min(100, performance)}%` }} />
                      <b style={{ left: `${Math.min(97, performance)}%` }} />
                    </div>
                  </div>

                  <div className="benefitMeters">
                    <h3>혜택 이용 현황</h3>
                    <div className="benefitMeterRows">
                      {card.meters.map((meter) => (
                        <div key={meter.label}>
                          <div>
                            <span>{meter.label}</span>
                            <small>
                              {won(meter.used_krw)} / {won(meter.cap_krw)}
                            </small>
                          </div>
                          <i>
                            <b
                              style={{
                                width: `${Math.min(
                                  100,
                                  (meter.used_krw / meter.cap_krw) * 100,
                                )}%`,
                              }}
                            />
                          </i>
                        </div>
                      ))}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>

          <div className="navigatorPolicy">
            <CircleCheck size={19} />
            <div>
              <strong>카드별 이용 안내</strong>
              <span>카드마다 얼마나 더 이용하면 되는지 확인할 수 있어요.</span>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
