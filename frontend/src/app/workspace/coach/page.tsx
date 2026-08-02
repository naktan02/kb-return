"use client";

/**
 * 예정 소비 문장을 구조화된 카드별 이용 계획으로 바꾸는 소비 코치 화면이다.
 * 금액·카드 코드는 서버 결과만 사용하고, 프론트는 입력·로딩·결과 표현만 맡는다.
 */
import { ExternalLink, Send, Sparkles } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { api } from "@/lib/api";
import { won } from "@/lib/format";

type CoachRecommendation = {
  in_scope: true;
  response_mode?: "BENEFIT_PLAN" | "BENEFIT_GUIDE" | "POLICY_CHECK";
  headline?: string;
  summary?: string;
  interpreted_budget_krw?: number;
  total_expected_benefit_krw?: number;
  total_expected_benefit_display?: string;
  allocations?: Array<{
    category: string;
    planned_amount_krw: number;
    card_name: string;
    card_code: string;
    expected_benefit_krw: number;
    benefit_unit: "KRW" | "MILEAGE";
    expected_benefit_value: number;
    expected_benefit_display: string;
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
  benefit_guides?: Array<{
    category: string;
    card_name: string;
    card_code: string;
    benefit_label: string;
    condition: string;
    source_url: string;
  }>;
  policy_checks?: Array<{
    card_code: string;
    card_name: string;
    benefit_eligible: boolean;
    expected_benefit_krw: number;
    benefit_reason: string;
    performance_eligible: boolean;
    performance_reason: string;
    policy_version: string;
    source_url: string;
    source_checked_at: string;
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

const promptExamples = [
  {
    label: "스타벅스에서 커피 사 먹으려는데, 2만원 쓰면 어떤 혜택이 있어요?",
    prompt: "스타벅스에서 커피 사 먹으려는데, 2만원 쓰면 어떤 혜택이 있어요?",
  },
  {
    label: "배달의민족에서 저녁 시키려는데, 5만원 쓰면 혜택받는 카드가 있어요?",
    prompt: "배달의민족에서 저녁 시키려는데, 5만원 쓰면 혜택받는 카드가 있어요?",
  },
  {
    label: "쿠팡에서 20만원 쓰려는데, 혜택받을 수 있는 카드가 있어요?",
    prompt: "쿠팡에서 20만원 쓰려는데, 혜택받을 수 있는 카드가 있어요?",
  },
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
  const [prompt, setPrompt] = useState(promptExamples[0].prompt);
  const [submittedPrompt, setSubmittedPrompt] = useState<string | null>(null);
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
    const question = prompt.trim();
    if (!question || loading) return;
    const startedAt = performance.now();
    setSubmittedPrompt(question);
    setPrompt("");
    setLoading(true);
    setPlan(null);
    setError(null);
    try {
      const nextPlan = await api<CoachPlan>("/api/v1/user/coach/plans", {
        method: "POST",
        body: JSON.stringify({ prompt: question, budget_krw: 800000 }),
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
    <AppShell title="KB Re:Turn 혜택 코치">
      <div className="coachPage">
        <section className={`coachAiDeck ${loading ? "isThinking" : ""}`}>
          <div className="coachStage">
            <div className="coachIntro">
              <motion.div
                className="coachIntroCopy"
                initial={{ opacity: 0, y: 9 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.34, delay: 0.06 }}
              >
                <h1>어떤 혜택이 있는지 물어보세요.</h1>
                <p>결제할 곳과 금액을 알려주시면 최고의 혜택을 추천해드릴게요.</p>
              </motion.div>
              <motion.div
                className="coachAvatar"
                initial={{ opacity: 0, scale: 0.88, y: 7 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                transition={{ duration: 0.38, ease: "easeOut" }}
              >
                <StarFriend friend="bibi" pose={1} motion="care" />
              </motion.div>
            </div>

            <AnimatePresence initial={false}>
              {!submittedPrompt && (
                <motion.div
                  key="coach-prompt-examples"
                  className="promptChips"
                  initial="hidden"
                  animate="visible"
                  exit={{ opacity: 0, y: -8, height: 0, paddingBottom: 0 }}
                  variants={{
                    hidden: { opacity: 0, y: 8 },
                    visible: {
                      opacity: 1,
                      y: 0,
                      transition: {
                        staggerChildren: 0.055,
                        delayChildren: 0.12,
                      },
                    },
                  }}
                  transition={{ duration: 0.24, ease: "easeOut" }}
                >
                  {promptExamples.map((example) => (
                    <motion.button
                      type="button"
                      key={example.prompt}
                      aria-label={example.prompt}
                      aria-pressed={prompt === example.prompt}
                      onClick={() => {
                        setPrompt(example.prompt);
                        setSubmittedPrompt(null);
                        setPlan(null);
                        setError(null);
                      }}
                      disabled={loading}
                      variants={{
                        hidden: { opacity: 0, y: 8 },
                        visible: { opacity: 1, y: 0 },
                      }}
                      transition={{ duration: 0.28, ease: "easeOut" }}
                      whileTap={{ scale: 0.985 }}
                    >
                      {example.label}
                    </motion.button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>

            <div className="coachResponseViewport" aria-live="polite">
              <AnimatePresence mode="wait">
                {submittedPrompt && (
                  <motion.div
                    key={submittedPrompt}
                    className="coachQuestionBubble"
                    initial={{ opacity: 0, y: 18, scale: 0.98 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -8 }}
                    transition={{ duration: 0.3, ease: "easeOut" }}
                  >
                    <span>나</span>
                    <p>{submittedPrompt}</p>
                  </motion.div>
                )}
              </AnimatePresence>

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
                      <small>KB Re:Turn이 찾아주고 있어요</small>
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
                          setSubmittedPrompt(null);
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
                    <h2>
                      {plan.response_mode === "POLICY_CHECK" ||
                      plan.response_mode === "BENEFIT_GUIDE"
                        ? plan.headline
                        : `${plan.total_expected_benefit_display ?? won(plan.total_expected_benefit_krw ?? 0)} 받을 수 있어요`}
                    </h2>
                    <p>
                      {plan.response_mode === "POLICY_CHECK" ||
                      plan.response_mode === "BENEFIT_GUIDE"
                        ? plan.summary
                        : `${won(plan.interpreted_budget_krw ?? 0)} 결제 기준`}
                    </p>
                  </div>
                  {plan.response_mode === "POLICY_CHECK" ? (
                    <ul className="coachPolicyChecks">
                      {(plan.policy_checks ?? []).map((check) => (
                        <li key={check.card_code}>
                          <div className="coachPolicyTitle">
                            <strong>{check.card_name}</strong>
                            <span className={check.benefit_eligible ? "isPositive" : ""}>
                              {check.benefit_eligible ? "혜택 적용" : "혜택 제외"}
                            </span>
                            <span
                              className={check.performance_eligible ? "isPositive" : ""}
                            >
                              {check.performance_eligible ? "실적 인정" : "실적 제외"}
                            </span>
                          </div>
                          <p>{check.benefit_reason}</p>
                          <p>{check.performance_reason}</p>
                          <a href={check.source_url} target="_blank" rel="noreferrer">
                            상품 조건 보기 <ExternalLink size={14} aria-hidden="true" />
                          </a>
                        </li>
                      ))}
                    </ul>
                  ) : plan.response_mode === "BENEFIT_GUIDE" ? (
                    <ul className="coachBenefitGuides">
                      {(plan.benefit_guides ?? []).map((guide) => (
                        <li key={`${guide.card_code}-${guide.benefit_label}`}>
                          <small>{guide.category}</small>
                          <strong>{guide.card_name}</strong>
                          <b>{guide.benefit_label}</b>
                          <p>{guide.condition}</p>
                          <a href={guide.source_url} target="_blank" rel="noreferrer">
                            상품 조건 보기 <ExternalLink size={14} aria-hidden="true" />
                          </a>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <ol>
                      {(plan.allocations ?? []).map((allocation) => (
                        <li key={`${allocation.card_code}-${allocation.category}`}>
                          <div>
                            <small>{allocation.category}</small>
                            <strong>{allocation.card_name}</strong>
                            <p>{allocation.reason}</p>
                          </div>
                          <aside>
                            <small>예상 혜택</small>
                            <strong>+{allocation.expected_benefit_display}</strong>
                          </aside>
                        </li>
                      ))}
                    </ol>
                  )}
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
