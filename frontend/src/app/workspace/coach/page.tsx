"use client";

/**
 * 예정 소비 문장을 구조화된 카드별 이용 계획으로 바꾸는 소비 코치 화면이다.
 * 금액·카드 코드는 서버 결과만 사용하고, 프론트는 입력·로딩·결과 표현만 맡는다.
 */
import {
  ArrowRight,
  Bot,
  Check,
  ChevronRight,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { api } from "@/lib/api";
import { won } from "@/lib/format";

type CoachPlan = {
  interpreted_budget_krw: number;
  allocations: Array<{
    category: string;
    planned_amount_krw: number;
    card_name: string;
    card_code: string;
    performance_gap_krw: number;
    reason: string;
  }>;
  additional_spend_krw: number;
  guardrail: string;
  explanation_source: string;
  assumptions: string[];
};

const prompts = [
  "커피 10만원, 교통 8만원 어떻게 나눠 써?",
  "쿠팡에서 20만원 결제할 예정이야",
  "여행 예산 80만원 카드 추천해줘",
];

export default function CoachPage() {
  const [prompt, setPrompt] = useState(prompts[0]);
  const [plan, setPlan] = useState<CoachPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (!prompt.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      setPlan(
        await api<CoachPlan>("/api/v1/user/coach/plans", {
          method: "POST",
          body: JSON.stringify({ prompt, budget_krw: 800000 }),
        }),
      );
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "계획을 만들지 못했습니다.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell title="KB Re:Turn 혜택 코치" action={<Bot size={20} />}>
      <div className="coachPage">
        <section className="coachIntro">
          <div>
            <span>KB Re:Turn과 함께 카드 골라 보기</span>
            <h1>어디서 얼마 쓸지 이야기해 주세요.</h1>
            <p>어떤 카드가 좋을지 같이 골라 볼게요.</p>
          </div>
          <StarFriend friend="bibi" pose={1} motion="care" />
        </section>

        <div className="promptChips">
          {prompts.map((item) => (
            <button type="button" key={item} onClick={() => setPrompt(item)}>
              {item}
            </button>
          ))}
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
          />
          <div>
            <span>{prompt.length}/600</span>
            <button type="submit" disabled={loading}>
              {loading ? <Sparkles size={19} /> : <Send size={19} />}
              {loading ? "KB Re:Turn이 생각하는 중" : "같이 골라 보기"}
            </button>
          </div>
        </form>
        {error && <p className="inlineError">{error}</p>}

        {!plan && (
          <section className="coachPrinciples">
            <ShieldCheck size={22} />
            <div>
              <strong>내 예산 안에서 알맞은 카드를 같이 찾아볼게요</strong>
              <span>어디서 어떤 카드를 쓰면 좋을지 차근차근 알려드려요.</span>
            </div>
          </section>
        )}

        {plan && (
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
              <span>이렇게 이용해 볼까요?</span>
              <h2>{won(plan.interpreted_budget_krw)} 혜택 계획</h2>
              <p>{plan.guardrail}</p>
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
                    <strong>{won(allocation.planned_amount_krw)}</strong>
                    <ChevronRight size={17} />
                  </aside>
                </li>
              ))}
            </ol>
            <div className="coachGuardrail">
              <Check size={17} />
              다음 달 혜택까지 조금만 더 <strong>{won(plan.additional_spend_krw)}</strong>
            </div>
            <button className="coachApplyButton" type="button">
              카드별로 같이 살펴보기
              <ArrowRight size={18} />
            </button>
          </motion.section>
        )}
      </div>
    </AppShell>
  );
}
