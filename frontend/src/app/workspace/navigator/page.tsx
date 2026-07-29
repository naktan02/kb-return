"use client";

import { ChevronRight, CircleCheck, Info, Sparkles, Target } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { compactWon, won } from "@/lib/format";

export default function NavigatorPage() {
  const { data, loading, error, refresh } = useResource(endpoints.navigator, []);

  return (
    <AppShell title="혜택 내비게이터" action={<Target size={20} />}>
      {loading && <LoadingState label="실적과 한도를 대사하고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="navigatorPage">
          <section className="navigatorLead">
            <span>7월 29일 기준</span>
            <h1>
              더 쓰지 않아도
              <br />
              혜택은 더 받을 수 있어요.
            </h1>
            <p>예정된 결제의 카드만 바꾸는 방법을 먼저 안내합니다.</p>
          </section>

          <section className="guidanceBanner">
            <Sparkles size={22} />
            <div>
              <small>이번 주 추천</small>
              <strong>{data.guidance.title}</strong>
              <p>{data.guidance.body}</p>
            </div>
            <span>추가 지출 0원</span>
            <StarFriend
              friend="kiki"
              pose={1}
              motion="action"
              className="navigatorFriend"
            />
          </section>

          {data.cards.map((card) => {
            const performance =
              (card.current_month_spend_krw / card.next_tier_spend_krw) * 100;
            return (
              <section className="navigatorCard" key={card.card_code}>
                <div className="navigatorCardHead">
                  <CardVisual
                    name={card.card_name}
                    code={card.card_code}
                    accent={card.accent}
                    size="small"
                  />
                  <div>
                    <span>보유 카드</span>
                    <h2>{card.card_name}</h2>
                    <p>
                      다음 실적까지 <strong>{won(card.remaining_to_tier_krw)}</strong>
                    </p>
                  </div>
                  <ChevronRight size={19} />
                </div>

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
                  <div className="benefitMeterSummary">
                    <span>혜택 사용</span>
                    <strong>{won(card.benefit_used_krw)}</strong>
                    <small>{won(card.benefit_remaining_krw)} 남음</small>
                  </div>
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
              </section>
            );
          })}

          <div className="navigatorPolicy">
            <CircleCheck size={19} />
            <div>
              <strong>과소비 방지 원칙 적용</strong>
              <span>실적 달성을 위한 추가 지출은 추천하지 않습니다.</span>
            </div>
            <Info size={17} />
          </div>
        </div>
      )}
    </AppShell>
  );
}
