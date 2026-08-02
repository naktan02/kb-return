"use client";

/**
 * 전월 이용금액으로 이번 달 적용 구간을, 이번 달 이용금액으로 다음 달 예상
 * 구간을 보여준다. 서버가 확정한 구간과 금액만 사용하며 화면에서 정책 경계를
 * 추정하지 않는다.
 */
import { ChevronRight, CircleCheck, Sparkles, Target } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { compactWon, won } from "@/lib/format";
import type { NavigatorData } from "@/lib/types";

type PerformanceTier = NavigatorData["cards"][number]["performance_tiers"][number];

function tierOrdinal(tiers: PerformanceTier[], threshold: number) {
  const index = tiers.findIndex((tier) => tier.threshold_krw === threshold);
  return index >= 0 ? `${index + 1}구간` : "구간 미달성";
}

function tierName(
  amount: number,
  hasTiers: boolean,
  tiers: PerformanceTier[],
) {
  if (!hasTiers) return "실적 조건 없이";
  if (amount > 0) return tierOrdinal(tiers, amount);
  return "구간 미달성";
}

function benefitPreview(labels: string[]) {
  if (!labels.length) return "";
  return labels.length === 1 ? labels[0] : `${labels[0]} 외 ${labels.length - 1}개`;
}

export default function NavigatorPage() {
  const { data, loading, error, refresh } = useResource(endpoints.navigator, []);
  const progressingCards =
    data?.cards.filter(
      (card) =>
        card.next_tier_spend_krw !== null && card.remaining_to_tier_krw > 0,
    ) ?? [];
  const featuredCard = progressingCards.length
    ? progressingCards.reduce((nearest, card) =>
        card.remaining_to_tier_krw < nearest.remaining_to_tier_krw ? card : nearest,
      )
    : data?.cards[0];
  const featuredProgress = featuredCard?.tier_progress_percent ?? 0;
  const orderedCards = data
    ? [...data.cards].sort(
        (a, b) =>
          Number(a.next_tier_spend_krw === null) -
            Number(b.next_tier_spend_krw === null) ||
          a.remaining_to_tier_krw - b.remaining_to_tier_krw,
      )
    : [];
  const asOfLabel = data
    ? new Intl.DateTimeFormat("ko-KR", {
        timeZone: "Asia/Seoul",
        month: "long",
        day: "numeric",
      }).format(new Date(data.as_of))
    : "";

  return (
    <AppShell title="다음 달 혜택 챙기기" action={<Target size={20} />}>
      {loading && (
        <LoadingState label="KB Re:Turn이 카드별 혜택을 살펴보고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="navigatorPage">
          <section className="navigatorLead">
            <span>{asOfLabel} 기준</span>
            <h1>
              다음 달 혜택도
              <br />
              같이 준비해 볼까요?
            </h1>
            <p>지금 받는 혜택과 다음 달 예상 구간을 함께 살펴봐요.</p>
          </section>

          {featuredCard && (
            <section className="navigatorSummary">
              <div className="navigatorSummaryCopy">
                <span>{data.guidance.eyebrow}</span>
                {featuredCard.next_tier_spend_krw === null ? (
                  <>
                    <strong className="navigatorReady">
                      {featuredCard.has_performance_tiers
                        ? `${featuredCard.performance_tiers.length}구간까지 왔어요!`
                        : "바로 혜택을 받을 수 있어요!"}
                    </strong>
                    <h2>{featuredCard.card_name}</h2>
                  </>
                ) : (
                  <>
                    <strong>{won(featuredCard.remaining_to_tier_krw)}</strong>
                    <h2>
                      {tierOrdinal(
                        featuredCard.performance_tiers,
                        featuredCard.next_tier_spend_krw,
                      )}
                      까지 조금만 더 이용해 볼까요?
                    </h2>
                  </>
                )}
                {featuredCard.next_tier_benefit_labels.length > 0 ? (
                  <p>
                    {tierOrdinal(
                      featuredCard.performance_tiers,
                      featuredCard.next_tier_spend_krw ?? 0,
                    )}
                    에서{" "}
                    {benefitPreview(featuredCard.next_tier_benefit_labels)} 혜택을
                    받을 수 있어요.
                  </p>
                ) : (
                  data.guidance.body && <p>{data.guidance.body}</p>
                )}
              </div>
              <div className="navigatorSummaryMeter">
                <div>
                  <span>이번 달 이용</span>
                  <strong>
                    {compactWon(featuredCard.current_month_spend_krw)}
                    {featuredCard.next_tier_spend_krw !== null
                      ? ` / ${compactWon(featuredCard.next_tier_spend_krw)}`
                      : ""}
                  </strong>
                </div>
                <i>
                  <motion.b
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: featuredProgress / 100 }}
                    transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
                  />
                </i>
                <small>
                  다음 달 예상 ·{" "}
                  {tierName(
                    featuredCard.projected_tier_spend_krw,
                    featuredCard.has_performance_tiers,
                    featuredCard.performance_tiers,
                  )}
                </small>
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
          </div>

          <div className="navigatorCardList">
            {orderedCards.map((card) => (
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
                  <div className="navigatorCardIdentity">
                    <span>보유 카드</span>
                    <h2>{card.card_name}</h2>
                  </div>
                  <div className="navigatorRemaining">
                    {!card.has_performance_tiers ? (
                      <>
                        <span>이용 구간</span>
                        <strong className="performanceComplete">
                          <CircleCheck size={15} /> 조건 없이
                        </strong>
                      </>
                    ) : card.next_tier_spend_krw === null ? (
                      <>
                        <span>다음 달 예상</span>
                        <strong className="performanceComplete">
                          <CircleCheck size={15} />{" "}
                          {card.performance_tiers.length}구간 달성
                        </strong>
                      </>
                    ) : (
                      <>
                        <span>
                          {tierOrdinal(
                            card.performance_tiers,
                            card.next_tier_spend_krw,
                          )}
                          까지
                        </span>
                        <strong>{won(card.remaining_to_tier_krw)} 남았어요</strong>
                      </>
                    )}
                  </div>
                  <ChevronRight size={19} />
                </Link>

                <div className="navigatorTierSnapshot">
                  <div>
                    <span>이번 달 적용 구간</span>
                    <strong>
                      {tierName(
                        card.current_benefit_tier_spend_krw,
                        card.has_performance_tiers,
                        card.performance_tiers,
                      )}
                    </strong>
                  </div>
                  <i aria-hidden="true" />
                  <div>
                    <span>다음 달 예상 구간</span>
                    <strong>
                      {tierName(
                        card.projected_tier_spend_krw,
                        card.has_performance_tiers,
                        card.performance_tiers,
                      )}
                    </strong>
                  </div>
                </div>

                {card.has_performance_tiers && (
                  <div className="performanceMeter">
                    <div className="meterLabel">
                      <span>이번 달 이용</span>
                      <strong>
                        {compactWon(card.current_month_spend_krw)}
                        {card.next_tier_spend_krw !== null
                          ? ` / ${compactWon(card.next_tier_spend_krw)}`
                          : ""}
                      </strong>
                    </div>
                    <div className="meterTrack">
                      <motion.i
                        initial={{ scaleX: 0 }}
                        animate={{ scaleX: card.tier_progress_percent / 100 }}
                        transition={{ duration: 0.85, ease: [0.16, 1, 0.3, 1] }}
                      />
                      <b
                        style={{
                          left: `${Math.min(97, card.tier_progress_percent)}%`,
                        }}
                      />
                    </div>
                  </div>
                )}

                {card.performance_tiers.length > 0 && (
                  <div
                    className="navigatorTierSteps"
                    aria-label={`${card.card_name} 실적 구간`}
                  >
                    {card.performance_tiers.map((tier, index) => (
                      <div
                        className={`navigatorTierStep ${tier.next_month_status.toLowerCase()}`}
                        key={tier.threshold_krw}
                      >
                        <div>
                          <motion.i
                            initial={{ scale: 0 }}
                            animate={{ scale: 1 }}
                            transition={{
                              delay: 0.12 + index * 0.1,
                              type: "spring",
                              stiffness: 360,
                              damping: 22,
                            }}
                          />
                          {index < card.performance_tiers.length - 1 && (
                            <b aria-hidden="true" />
                          )}
                        </div>
                        <strong>{index + 1}구간</strong>
                        <span>
                          {compactWon(tier.threshold_krw)} ·{" "}
                          {tier.next_month_status === "ACHIEVED"
                            ? "도착"
                            : tier.next_month_status === "NEXT"
                              ? "다음"
                              : "그다음"}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {card.next_tier_benefit_labels.length > 0 && (
                  <div className="navigatorNextBenefit">
                    <Sparkles size={17} />
                    <div>
                      <span>
                        {tierOrdinal(
                          card.performance_tiers,
                          card.next_tier_spend_krw ?? 0,
                        )}
                        에서 더 받을 수 있어요
                      </span>
                      <strong>
                        {benefitPreview(card.next_tier_benefit_labels)}
                      </strong>
                    </div>
                  </div>
                )}

                {card.meters.length > 0 && (
                  <div className="benefitMeters">
                    <h3>혜택은 얼마나 챙겼을까요?</h3>
                    <div className="benefitMeterRows">
                      {card.meters.map((meter) => (
                        <div
                          className={
                            meter.available_this_month ? "" : "benefitMeterLocked"
                          }
                          key={meter.rule_id}
                        >
                          <div>
                            <span>{meter.label}</span>
                            <small>
                              {meter.available_this_month
                                ? `${won(meter.used_krw)} / ${won(meter.cap_krw)}`
                                : `${tierOrdinal(
                                    card.performance_tiers,
                                    meter.minimum_previous_spend_krw,
                                  )}부터`}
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
                )}
              </article>
            ))}
          </div>

          <div className="navigatorPolicy">
            <CircleCheck size={19} />
            <div>
              <strong>지난달과 이번 달을 나눠서 확인했어요</strong>
              <span>
                지난달 이용금액은 지금 받는 혜택에, 이번 달 이용금액은 다음 달
                예상 구간에 반영해요.
              </span>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
