"use client";

/**
 * 카드 한 종의 정책 요약, 연회비를 뺀 예상 혜택, 공식 출처를 보여주는 화면이다.
 * URL 카드 코드는 서버에서 다시 검증하며 발급 이동 가능 여부도 서버 응답을 따른다.
 */
import { ArrowUpRight, Check, ExternalLink, Info, ShieldCheck } from "lucide-react";
import { useParams } from "next/navigation";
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

  return (
    <AppShell title="추천 카드" back>
      {loading && <LoadingState label="카드 혜택을 확인하고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="cardDetailPage">
          <section className="cardDetailHero">
            <span>나의 소비패턴 1순위</span>
            <h1>{data.name}</h1>
            <p>{data.description}</p>
            <CardVisual
              name={data.name}
              code={data.code}
              accent={data.accent}
              size="large"
            />
            <div className="cardProjection">
              <span>1년 동안 받을 수 있는 혜택</span>
              <strong>{won(data.annual_projection.net_benefit_krw)}</strong>
              <small>{data.annual_projection.basis}</small>
            </div>
          </section>

          <section className="cardPolicyList">
            <div className="sectionTitleRow">
              <div>
                <span>주요 혜택</span>
                <h2>받을 수 있는 핵심 혜택</h2>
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
          </section>

          <section className="feeComparison">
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
            발급하러 가기
            <ArrowUpRight size={19} />
          </a>
          <p className="applicationNotice">
            실제 카드 발급은 KB국민카드의 심사와 상품설명서 확인을 거쳐 진행됩니다.
          </p>
        </div>
      )}
    </AppShell>
  );
}
