"use client";

/**
 * 카드 한 종의 정책 요약, 연회비를 뺀 예상 혜택, 공식 출처를 보여주는 화면이다.
 * URL 카드 코드는 서버에서 다시 검증하며 발급 이동 가능 여부도 서버 응답을 따른다.
 */
import { ArrowUpRight, Check, ExternalLink, Info, ShieldCheck } from "lucide-react";
import { useParams } from "next/navigation";
import { useMemo } from "react";
import { AppShell } from "@/components/app-shell";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { won } from "@/lib/format";

export default function CardDetailPage() {
  const params = useParams<{ cardCode: string }>();
  const { data, loading, error, refresh } = useResource(
    () => endpoints.card(params.cardCode),
    [params.cardCode],
  );
  const performanceTiers = useMemo(() => {
    if (!data) return [];
    const thresholds = Array.from(
      new Set(
        data.rules
          .map((rule) => rule.minimum_previous_spend_krw)
          .filter((amount) => amount > 0),
      ),
    ).sort((a, b) => a - b);
    return thresholds.map((threshold) => {
      const unlocked = data.rules.filter(
        (rule) => rule.minimum_previous_spend_krw === threshold,
      );
      return {
        threshold,
        unlockedLabels: unlocked.map((rule) => rule.label),
        activeBenefitCount: data.rules.filter(
          (rule) => rule.minimum_previous_spend_krw <= threshold,
        ).length,
      };
    });
  }, [data]);

  return (
    <AppShell title="이 카드 어때요?" back>
      {loading && (
        <LoadingState label="KB Re:Turn이 카드 혜택을 확인하고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="cardDetailPage">
          <section className="cardDetailHero">
            <span>
              {data.calculation_ready ? "내 소비와 잘 맞는 카드" : "KB국민카드"}
            </span>
            <h1>{data.name}</h1>
            <p>{data.description}</p>
            <CardVisual
              name={data.name}
              code={data.code}
              accent={data.accent}
              imageUrl={data.image_url}
              size="large"
            />
            {data.annual_projection && (
              <div className="cardProjection">
                <span>1년 동안 어떤 혜택을 받을까요?</span>
                <strong>{won(data.annual_projection.net_benefit_krw)}</strong>
                <small>{data.annual_projection.basis}</small>
              </div>
            )}
          </section>

          {performanceTiers.length > 0 && (
            <section className="cardPerformanceTiers">
              <div className="sectionTitleRow">
                <div>
                  <span>전월 이용 구간</span>
                  <h2>이용금액에 따라 혜택이 더해져요</h2>
                </div>
                <ShieldCheck size={23} />
              </div>
              <ol>
                {performanceTiers.map((tier, index) => (
                  <li key={tier.threshold}>
                    <div>
                      <i aria-hidden="true">{index + 1}</i>
                      {index < performanceTiers.length - 1 && (
                        <b aria-hidden="true" />
                      )}
                    </div>
                    <div>
                      <strong>{won(tier.threshold)} 구간</strong>
                      <span>
                        {tier.unlockedLabels.length === 1
                          ? tier.unlockedLabels[0]
                          : `${tier.unlockedLabels[0]} 외 ${tier.unlockedLabels.length - 1}개`}
                      </span>
                      <small>이 구간에서 {tier.activeBenefitCount}개 혜택 적용</small>
                    </div>
                  </li>
                ))}
              </ol>
            </section>
          )}

          {data.rules.length > 0 && <section className="cardPolicyList">
            <div className="sectionTitleRow">
              <div>
                <span>주요 혜택</span>
                <h2>이 카드에는 이런 혜택이 있어요</h2>
              </div>
              <ShieldCheck size={23} />
            </div>
            <ul>
              {data.rules.map((rule) => (
                <li key={rule.id}>
                  <Check size={16} />
                  <div>
                    <strong>{rule.label}</strong>
                    <span>
                      {rule.minimum_previous_spend_krw
                        ? `전월 ${won(rule.minimum_previous_spend_krw)} 이상`
                        : "전월실적 조건 없음"}
                      {rule.monthly_cap_krw
                        ? ` · 월 ${won(rule.monthly_cap_krw)} 한도`
                        : " · 한도 없음"}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </section>}

          {data.annual_projection && <section className="feeComparison">
            <div>
              <span>1년 예상 혜택</span>
              <strong>{won(data.annual_projection.estimated_benefit_krw)}</strong>
            </div>
            <div>
              <span>연회비</span>
              <strong>-{won(data.annual_projection.annual_fee_krw)}</strong>
            </div>
            <div className="feeNet">
              <span>연간 순혜택</span>
              <strong>{won(data.annual_projection.net_benefit_krw)}</strong>
            </div>
          </section>}

          <section className="applicationBridge">
            <span>{data.calculation_ready ? "내 소비 기준" : "상품 안내"}</span>
            <h2>{data.application_bridge.title}</h2>
            <p>{data.application_bridge.body}</p>
            {data.break_even && data.break_even.months_to_fee_recovery > 0 && (
              <small>
                비슷한 혜택을 받으면 약 {data.break_even.months_to_fee_recovery}개월
                안에 연회비만큼의 혜택을 받을 수 있어요.
              </small>
            )}
          </section>

          <div className="cardSource">
            <Info size={16} />
            <div>
              <strong>KB국민카드의 공식 혜택 정보를 확인했어요</strong>
              <span>자세한 내용은 공식 안내에서 확인할 수 있어요.</span>
            </div>
            <a href={data.source_url} target="_blank" rel="noreferrer">
              <ExternalLink size={17} />
            </a>
          </div>

          <a
            className="fullWidthCta"
            href={data.application_url}
            target="_blank"
            rel="noreferrer"
          >
            {data.application_bridge.cta_label}
            <ArrowUpRight size={19} />
          </a>
          <div
            className="applicationNotice"
            role="note"
            aria-label="신용카드 이용 안내"
          >
            <p>
              상환능력에 비해 신용카드 사용액이 과도할 경우 귀하의
              개인신용평점이 하락할 수 있습니다.
            </p>
            <p>
              개인신용평점 하락 시 금융거래 관련된 불이익이 발생할 수
              있습니다.
            </p>
            <p>
              일정기간 원리금을 연체할 경우, 모든 원리금을 변제할 의무가
              발생할 수 있습니다.
            </p>
          </div>
        </div>
      )}
    </AppShell>
  );
}
