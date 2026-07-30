"use client";

/**
 * 보유 카드별 전월 실적과 이번 달 혜택 사용 상태를 한 흐름으로 보여준다.
 * 막대 길이는 서버 금액의 비율만 시각화하며 한도·실적 금액을 화면에서 추정하지 않는다.
 */
import { ChevronRight, CircleCheck, Target } from "lucide-react";
import { motion } from "motion/react";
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
  const incompleteCards = data?.cards.filter((card) => !card.performance_met) ?? [];
  const featuredCard = incompleteCards.length
    ? incompleteCards.reduce((nearest, card) =>
        card.remaining_to_tier_krw < nearest.remaining_to_tier_krw ? card : nearest,
      )
    : data?.cards[0];
  const featuredProgress = featuredCard
    ? Math.min(
        100,
        (featuredCard.previous_month_spend_krw /
          featuredCard.next_tier_spend_krw) *
          100,
      )
    : 0;
  const orderedCards = data
    ? [...data.cards].sort(
        (a, b) =>
          Number(a.performance_met) - Number(b.performance_met) ||
          a.remaining_to_tier_krw - b.remaining_to_tier_krw,
      )
    : [];

  return (
    <AppShell title="다음 달 혜택 챙기기" action={<Target size={20} />}>
      {loading && (
        <LoadingState label="KB Re:Turn이 카드별 혜택을 살펴보고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="navigatorPage">
          <section className="navigatorLead">
            <span>7월 29일 기준</span>
            <h1>
              다음 달 혜택도
              <br />
              같이 준비해 볼까요?
            </h1>
            <p>내 카드가 어디까지 왔는지 하나씩 같이 살펴봐요.</p>
          </section>

          {featuredCard && (
            <section className="navigatorSummary">
              <div className="navigatorSummaryCopy">
                <span>{data.guidance.eyebrow}</span>
                {featuredCard.performance_met ? (
                  <>
                    <strong className="navigatorReady">참 잘했어요!</strong>
                    <h2>{featuredCard.card_name}</h2>
                  </>
                ) : (
                  <>
                    <strong>{won(featuredCard.remaining_to_tier_krw)}</strong>
                    <h2>{featuredCard.card_name}로 조금만 더 이용해 볼까요?</h2>
                  </>
                )}
                {data.guidance.body && <p>{data.guidance.body}</p>}
              </div>
              <div className="navigatorSummaryMeter">
                <div>
                  <span>전월 실적</span>
                  <strong>
                    {compactWon(featuredCard.previous_month_spend_krw)} /{" "}
                    {compactWon(featuredCard.next_tier_spend_krw)}
                  </strong>
                </div>
                <i>
                  <motion.b
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: featuredProgress / 100 }}
                    transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
                  />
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
              <span>내 카드 둘러보기</span>
              <h2>카드는 어디까지 왔을까요?</h2>
            </div>
            <p>조금만 더 이용하면 되는 카드부터 함께 볼까요?</p>
          </div>

          <div className="navigatorCardList">
            {orderedCards.map((card) => {
              const performance =
                (card.previous_month_spend_krw / card.next_tier_spend_krw) *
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
                      imageUrl={card.image_url}
                      size="small"
                    />
                    <div>
                      <span>보유 카드</span>
                      <h2>{card.card_name}</h2>
                    </div>
                    <div className="navigatorRemaining">
                      {card.performance_met ? (
                        <>
                          <span>다음 달 혜택</span>
                          <strong className="performanceComplete">
                            <CircleCheck size={15} /> 다 챙겼어요
                          </strong>
                        </>
                      ) : (
                        <>
                          <span>조금만 더</span>
                          <strong>{won(card.remaining_to_tier_krw)}</strong>
                        </>
                      )}
                    </div>
                    <ChevronRight size={19} />
                  </Link>

                  <div className="performanceMeter">
                    <div className="meterLabel">
                      <span>전월 실적</span>
                      <strong>
                        {compactWon(card.previous_month_spend_krw)} /{" "}
                        {compactWon(card.next_tier_spend_krw)}
                      </strong>
                    </div>
                    <div className="meterTrack">
                      <motion.i
                        initial={{ scaleX: 0 }}
                        animate={{ scaleX: Math.min(100, performance) / 100 }}
                        transition={{ duration: 0.85, ease: [0.16, 1, 0.3, 1] }}
                      />
                      <b style={{ left: `${Math.min(97, performance)}%` }} />
                    </div>
                  </div>

                  <div className="benefitMeters">
                    <h3>혜택은 얼마나 챙겼을까요?</h3>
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
              <strong>궁금한 카드를 눌러 보세요</strong>
              <span>얼마나 더 이용하면 되는지 쉽게 알려드릴게요.</span>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
