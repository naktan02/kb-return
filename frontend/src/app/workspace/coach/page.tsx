"use client";

/**
 * 예정 소비 문장을 구조화된 카드별 이용 계획으로 바꾸는 소비 코치 화면이다.
 * 금액·카드 코드는 서버 결과만 사용하고, 프론트는 입력·로딩·결과 표현만 맡는다.
 */
import {
  ArrowRight,
  Bot,
  Check,
  Send,
  Sparkles,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { api } from "@/lib/api";
import { won } from "@/lib/format";

type CoachRecommendation = {
  in_scope: true;
  interpreted_budget_krw: number;
  total_expected_benefit_krw: number;
  allocations: Array<{
    category: string;
    planned_amount_krw: number;
    card_name: string;
    card_code: string;
    expected_benefit_krw: number;
    benefit_label: string;
    performance_gap_krw: number;
    remaining_after_plan_krw: number;
    current_month_spend_krw: number;
    current_tier_spend_krw: number;
    next_tier_spend_krw: number | null;
    projected_tier_spend_krw: number;
    next_tier_benefit_labels: string[];
    reason: string;
  }>;
  additional_spend_krw: number;
  guardrail: string;
  explanation_source: string;
  assumptions: string[];
};

type CoachRefusal = {
  in_scope: false;
  message: string;
  suggestions: string[];
  explanation_source: string;
  refusal_code: string;
};

type CoachPlan = CoachRecommendation | CoachRefusal;

const prompts = [
  "커피에 10만원 쓰면 어떤 혜택이 있어요?",
  "쿠팡에서 20만원 결제하면 얼마를 아낄 수 있어요?",
  "여행비 80만원은 어떤 카드로 결제할까요?",
];

const thinkingStages = [
  "질문 속 소비 계획을 정리하고 있어요.",
  "보유 카드와 이용 실적을 확인하고 있어요.",
  "혜택 조건과 이용 구간을 체크하고 있어요.",
  "알맞은 카드 이용 순서를 준비하고 있어요.",
];

// 응답이 빨라도 분석 과정을 읽을 수 있는 최소 시간을 확보한다. 금액과 카드
// 선택은 서버 응답을 그대로 사용하며, 지연은 화면 전환 경험에만 적용한다.
const MINIMUM_THINKING_MS = 3800;

export default function CoachPage() {
  const [prompt, setPrompt] = useState(prompts[0]);
  const [plan, setPlan] = useState<CoachPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [thinkingStep, setThinkingStep] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading) {
      setThinkingStep(0);
      return;
    }
    const timer = window.setInterval(() => {
      setThinkingStep((current) =>
        Math.min(current + 1, thinkingStages.length - 1),
      );
    }, 900);
    return () => window.clearInterval(timer);
  }, [loading]);

  async function submit() {
    if (!prompt.trim() || loading) return;
    const startedAt = performance.now();
    setLoading(true);
    setPlan(null);
    setError(null);
    try {
      const nextPlan = await api<CoachPlan>("/api/v1/user/coach/plans", {
        method: "POST",
        body: JSON.stringify({ prompt, budget_krw: 800000 }),
      });
      const remaining = Math.max(
        0,
        MINIMUM_THINKING_MS - (performance.now() - startedAt),
      );
      if (remaining > 0) {
        await new Promise((resolve) => window.setTimeout(resolve, remaining));
      }
      setPlan(nextPlan);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "계획을 만들지 못했습니다.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell title="KB Re:Turn 혜택 코치" action={<Bot size={20} />}>
      <div className="coachPage">
        <section className={`coachAiDeck ${loading ? "isThinking" : ""}`}>
          <div className="coachDeckGrid" aria-hidden="true" />
          <div className="coachStage">
            <div className="coachIntro">
              <div className="coachIntroCopy">
                <span>KB Re:Turn AI COACH</span>
                <h1>어떤 혜택이 있는지 물어보세요.</h1>
                <p>결제할 곳과 금액을 알려주면 받을 혜택을 찾아볼게요.</p>
              </div>
              <div className="coachHologramAvatar">
                <i aria-hidden="true" />
                <StarFriend friend="bibi" pose={1} motion="care" />
                <span aria-hidden="true" />
              </div>
            </div>

            <div className="promptChips">
              {prompts.map((item) => (
                <button
                  type="button"
                  key={item}
                  onClick={() => {
                    setPrompt(item);
                    setPlan(null);
                    setError(null);
                  }}
                  disabled={loading}
                >
                  {item}
                </button>
              ))}
            </div>

            <div className="coachResponseViewport" aria-live="polite">
              <AnimatePresence>
                {loading && (
                  <motion.div
                    className="coachThinking"
                    role="status"
                    initial={{ opacity: 0, y: 14 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -8 }}
                  >
                    <div className="coachNeonOrb" aria-hidden="true">
                      <span />
                      <i />
                    </div>
                    <div className="coachThinkingCopy">
                      <small>KB Re:Turn AI · ANALYZING</small>
                      <AnimatePresence mode="wait">
                        <motion.strong
                          key={thinkingStages[thinkingStep]}
                          initial={{ opacity: 0, y: 8, filter: "blur(4px)" }}
                          animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                          exit={{ opacity: 0, y: -6, filter: "blur(4px)" }}
                          transition={{ duration: 0.28 }}
                        >
                          {thinkingStages[thinkingStep]}
                        </motion.strong>
                      </AnimatePresence>
                      <div className="coachThinkingProgress" aria-hidden="true">
                        {thinkingStages.map((stage, index) => (
                          <span
                            className={index <= thinkingStep ? "active" : ""}
                            key={stage}
                          />
                        ))}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {error && <p className="inlineError">{error}</p>}

              {plan && !plan.in_scope && (
                <motion.section
                  className="coachRefusal"
                  initial={{ opacity: 0, y: 16 }}
                  animate={{ opacity: 1, y: 0 }}
                >
                  <div className="coachRefusalVisual" aria-hidden="true">
                    <StarFriend friend="bibi" pose={0} motion="care" />
                  </div>
                  <div>
                    <span>이 질문은 여기서 답하기 어려워요</span>
                    <h2>{plan.message}</h2>
                    <p>이렇게 물어보면 바로 찾아볼 수 있어요.</p>
                  </div>
                  <div className="coachRefusalSuggestions">
                    {plan.suggestions.map((suggestion) => (
                      <button
                        type="button"
                        key={suggestion}
                        onClick={() => {
                          setPrompt(suggestion);
                          setPlan(null);
                        }}
                      >
                        {suggestion}
                      </button>
                    ))}
                  </div>
                </motion.section>
              )}

              {plan && plan.in_scope && (
                <motion.section
                  className="coachPlan"
                  initial={{ opacity: 0, y: 18 }}
                  animate={{ opacity: 1, y: 0 }}
                >
                  <div className="coachPlanHead">
                    <StarFriend
                      friend="lamu"
                      pose={3}
                      motion="groove"
                      className="coachPlanFriend"
                    />
                    <span>이렇게 결제하면 받을 수 있어요</span>
                    <h2>
                      {won(plan.total_expected_benefit_krw)} 혜택을 받을 수 있어요
                    </h2>
                    <p>{won(plan.interpreted_budget_krw)} 결제 기준이에요.</p>
                  </div>
                  <ol>
                    {plan.allocations.map((allocation, index) => (
                      <li key={`${allocation.card_code}-${allocation.category}`}>
                        <span>{String(index + 1).padStart(2, "0")}</span>
                        <div>
                          <small>{allocation.category}</small>
                          <strong>{allocation.card_name}</strong>
                          <p>{allocation.reason}</p>
                        </div>
                        <aside>
                          <small>예상 혜택</small>
                          <strong>+{won(allocation.expected_benefit_krw)}</strong>
                        </aside>
                      </li>
                    ))}
                  </ol>
                  <div className="coachGuardrail">
                    <Check size={17} />
                    {plan.additional_spend_krw > 0 ? (
                      <>
                        다음 혜택 구간까지 조금만 더{" "}
                        <strong>{won(plan.additional_spend_krw)}</strong>
                      </>
                    ) : (
                      <strong>
                        예정한 소비로 다음 혜택 구간을 준비할 수 있어요
                      </strong>
                    )}
                  </div>
                  <button className="coachApplyButton" type="button">
                    카드별로 알아보기
                    <ArrowRight size={18} />
                  </button>
                </motion.section>
              )}
            </div>
          </div>

          <form
            className="coachComposer"
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <textarea
              aria-label="소비계획 질문"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              maxLength={600}
              disabled={loading}
              placeholder="어디에서 얼마를 결제할지 물어보세요."
            />
            <div className="coachComposerActions">
              <span>{prompt.length}/600</span>
              <button type="submit" disabled={loading}>
                {loading ? <Sparkles size={19} /> : <Send size={19} />}
                {loading ? "분석 중" : "알아보기"}
              </button>
            </div>
          </form>
        </section>
      </div>
    </AppShell>
  );
}
