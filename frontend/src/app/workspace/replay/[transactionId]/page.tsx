"use client";

/**
 * 결제 한 건에서 실제 받은 혜택과 KB카드 이용 시 혜택을 설명하는 핵심 화면이다.
 * 거래·정책 스냅샷·규칙 흔적·계산 해시를 한 응답에서 사용해 요약과 상세 근거가
 * 서로 다른 실행 결과를 가리키지 않게 한다.
 */
import {
  ArrowDown,
  ArrowUpRight,
  Check,
  ChevronDown,
  ExternalLink,
  Fingerprint,
  Info,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { motion } from "motion/react";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { api, endpoints } from "@/lib/api";
import { dateLabel, won } from "@/lib/format";

export default function ReplayPage() {
  const params = useParams<{ transactionId: string }>();
  const router = useRouter();
  const [showAudit, setShowAudit] = useState(false);
  const [showReason, setShowReason] = useState(false);
  const { data, loading, error, refresh } = useResource(
    () => endpoints.replay(params.transactionId),
    [params.transactionId],
  );
  const reasonTraces =
    data?.candidates[0]?.traces.filter(
      (trace) =>
        trace.outcome === "APPLIED" || trace.reason !== "대상 업종 불일치",
    ) ?? [];

  useEffect(() => {
    if (!showReason) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setShowReason(false);
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", closeOnEscape);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", closeOnEscape);
    };
  }, [showReason]);

  async function trackCta(cardCode: string) {
    // 행동 기록 실패가 고객의 카드 상세 이동을 막아서는 안 된다. 분석 이벤트는
    // 최선 노력으로 보내고 호출부의 사용자 흐름은 계속 진행한다.
    await api("/api/v1/user/recommendation-events", {
      method: "POST",
      body: JSON.stringify({
        replay_id: params.transactionId,
        card_code: cardCode,
        event_type: "APPLICATION_CTA",
      }),
    }).catch(() => undefined);
  }

  return (
    <AppShell title="결제 속 혜택 찾기" back>
      {loading && (
        <LoadingState label="KB Re:Turn이 결제 속 숨은 혜택을 찾고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && data.candidates[0] && (
        <div className="replayDetailPage">
          <section className="transactionReceipt">
            <span>{dateLabel(data.transaction.occurred_at)}</span>
            <h1>{data.transaction.merchant_name}</h1>
            <strong>{won(data.transaction.amount_krw)}</strong>
            <small>
              {data.transaction.origin_card.display_name} · 결제 완료
            </small>
          </section>

          <div className="replayConnector">
            <span>이 결제에는 어떤 혜택이 숨어 있었을까요?</span>
            <ArrowDown size={19} />
          </div>

          <motion.section
            className="benefitReveal"
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.16 }}
          >
            <span className="benefitRevealLabel">KB Re:Turn이 찾아낸 혜택</span>
            <strong>+{won(data.candidates[0].missed_benefit_krw)}</strong>
            <p>
              실제 혜택 {won(data.transaction.actual_reward_krw)} → KB카드 이용 시 혜택{" "}
              {won(data.candidates[0].expected_benefit_krw)}
            </p>
          </motion.section>

          <section className="recommendedCardFeature">
            <div className="recommendedCardVisual">
              <CardVisual
                name={data.candidates[0].card_name}
                code={data.candidates[0].card_code}
                accent={data.candidates[0].accent}
                size="large"
              />
            </div>
            <div className="recommendedCardCopy">
              <span>이 결제와 잘 맞는 카드</span>
              <h2>{data.candidates[0].card_name}</h2>
              <p>
                연회비를 빼고도 1년 동안{" "}
                <strong>{won(data.candidates[0].annual_net_benefit_krw)}</strong>{" "}
                더 받을 수 있어요.
              </p>
              <div className="tagRow">
                {data.candidates[0].tags.map((tag) => (
                  <span key={tag}>#{tag}</span>
                ))}
              </div>
            </div>
          </section>

          <section className="aiFitPanel">
            <div className="aiFitHeader">
              <div>
                <span>
                  <Sparkles size={16} />
                  나와 얼마나 잘 맞을까요?
                </span>
                <h2>{data.candidates[0].intelligence.grade}</h2>
              </div>
              <strong>
                {data.candidates[0].intelligence.score}
                <small>/100</small>
              </strong>
            </div>
            <p>{data.candidates[0].intelligence.summary}</p>
            <div className="aiSignalList">
              {data.candidates[0].intelligence.signals.map((signal, index) => (
                <div key={signal.code}>
                  <span>
                    <strong>{signal.label}</strong>
                    <em>
                      비중 {signal.weight}% · +{signal.weighted_points}점
                    </em>
                  </span>
                  <i>
                    <motion.b
                      initial={{ scaleX: 0 }}
                      animate={{ scaleX: signal.score / 100 }}
                      transition={{
                        duration: 0.72,
                        delay: 0.12 + index * 0.1,
                        ease: [0.16, 1, 0.3, 1],
                      }}
                    />
                  </i>
                  <small>{signal.evidence}</small>
                  <small className="signalNormalization">
                    {signal.score}점 기준 · {signal.normalization}
                  </small>
                </div>
              ))}
            </div>
            <div className="aiModelStamp">
              <span>추천 근거 4가지</span>
              <strong>
                기여점수 합계 {data.candidates[0].intelligence.score}점
              </strong>
            </div>
          </section>

          <button
            className="reasonTrigger"
            type="button"
            onClick={() => setShowReason(true)}
          >
            <span>
              <ShieldCheck size={20} />
            </span>
            <div>
              <strong>왜 이 카드일까요?</strong>
              <small>KB Re:Turn이 찾은 이유를 같이 살펴봐요</small>
            </div>
            <ChevronDown size={19} />
          </button>

          {showReason && (
            <div
              className="reasonSheetBackdrop"
              role="presentation"
              onClick={() => setShowReason(false)}
            >
              <section
                className="reasonSheet"
                role="dialog"
                aria-modal="true"
                aria-labelledby="reason-sheet-title"
                onClick={(event) => event.stopPropagation()}
              >
                <div className="reasonSheetHandle" aria-hidden="true" />
                <header>
                  <div>
                    <span>KB Re:Turn이 찾은 이유</span>
                    <h2 id="reason-sheet-title">
                      {data.candidates[0].card_name}가 잘 맞아요
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowReason(false)}
                    aria-label="닫기"
                  >
                    <X size={20} />
                  </button>
                </header>
                <p className="reasonSheetSummary">
                  결제금액과 카드 이용조건을 하나씩 함께 살펴봤어요.
                </p>
                <ol>
                  {reasonTraces.map((trace) => (
                    <li
                      key={trace.rule_id}
                      className={trace.outcome === "APPLIED" ? "applied" : ""}
                    >
                      <span>
                        {trace.outcome === "APPLIED" ? <Check size={15} /> : "—"}
                      </span>
                      <div>
                        <strong>{trace.label}</strong>
                        <small>{trace.reason}</small>
                      </div>
                      {trace.outcome === "APPLIED" && (
                        <em>+{won(trace.applied_benefit_krw)}</em>
                      )}
                    </li>
                  ))}
                </ol>
                <footer>
                  <span>혜택 정보 확인일</span>
                  <strong>2026.07.29</strong>
                </footer>
              </section>
            </div>
          )}

          <button
            className="auditDisclosure"
            type="button"
            onClick={() => setShowAudit((value) => !value)}
            aria-expanded={showAudit}
            aria-label="혜택 조건 자세히 보기"
          >
            <span>
              <Fingerprint size={18} />
              혜택 조건 자세히 보기
            </span>
            <ChevronDown className={showAudit ? "open" : ""} size={18} />
          </button>
          {showAudit && (
            <div className="auditPanel">
              <dl>
                <div>
                  <dt>혜택 정보 확인일</dt>
                  <dd>2026.07.29</dd>
                </div>
                <div>
                  <dt>적용한 혜택 정보</dt>
                  <dd>{data.candidates[0].policy_version}</dd>
                </div>
                <div>
                  <dt>원 결제수단</dt>
                  <dd>{data.transaction.origin_card.display_name}</dd>
                </div>
                <div>
                  <dt>추천 설명 기준</dt>
                  <dd>{data.candidates[0].intelligence.algorithm_version}</dd>
                </div>
                <div>
                  <dt>추천 점수 구성</dt>
                  <dd>{data.candidates[0].intelligence.score_formula}</dd>
                </div>
              </dl>
              <p className="auditScopeNote">
                이전 카드에서 실제로 받은 혜택만 반영했어요. 확인할 수 없는
                혜택은 비교에서 뺐어요.
              </p>
              <div className="auditLinks">
                <a
                  href={data.candidates[0].source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  추천 카드 공식 혜택 보기 <ExternalLink size={14} />
                </a>
                {data.transaction.origin_card.source_url &&
                  data.transaction.origin_card.issuer_code !== "KB_CARD" && (
                    <a
                      href={data.transaction.origin_card.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      이전에 사용한 카드 공식 혜택 보기 <ExternalLink size={14} />
                    </a>
                  )}
              </div>
            </div>
          )}

          <div className="replayNotice">
            <Info size={16} />
            <p>{data.calculation_notice}</p>
          </div>

          <div className="stickyCta">
            <button
              className="secondaryAction"
              type="button"
              onClick={() =>
                router.push(`/workspace/cards/${data.candidates[0].card_code}`)
              }
            >
              혜택 자세히
            </button>
            {data.candidates[0].intelligence.ready_for_application ? (
              <a
                className="primaryAction"
                href={data.candidates[0].source_url}
                target="_blank"
                rel="noreferrer"
                onClick={() => void trackCta(data.candidates[0].card_code)}
              >
                발급하러 가기
                <ArrowUpRight size={18} />
              </a>
            ) : (
              <button
                className="primaryAction"
                type="button"
                onClick={() => router.push("/workspace/navigator")}
              >
                내 카드 먼저 확인
                <ArrowUpRight size={18} />
              </button>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
