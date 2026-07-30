"use client";

import { CheckCircle2, Info } from "lucide-react";
import { AppShell } from "@/components/app-shell";

const steps = [
  ["결제 내역 확인", "이번 달 카드 결제 내역과 사용 카드를 확인해요."],
  ["카드 혜택 적용", "가맹점 업종, 전월 실적, 월 한도 등 카드 조건을 적용해요."],
  ["혜택 결과 정리", "받은 혜택과 더 받을 수 있었던 혜택을 월간으로 정리해요."],
];

export default function BenefitGuidePage() {
  return (
    <AppShell>
      <div className="benefitGuidePage">
        <section className="benefitGuideIntro">
          <Info size={22} aria-hidden="true" />
          <span>혜택 계산 기준</span>
          <h1>이번 달 혜택은<br />이렇게 계산해요</h1>
          <p>카드별 조건과 결제 내역을 함께 확인해 월간 혜택 결과를 보여드려요.</p>
        </section>

        <section className="benefitGuideSteps" aria-label="혜택 계산 절차">
          {steps.map(([title, body], index) => (
            <article key={title}>
              <span>{index + 1}</span>
              <div>
                <strong>{title}</strong>
                <p>{body}</p>
              </div>
            </article>
          ))}
        </section>

        <section className="benefitGuideNotice">
          <CheckCircle2 size={18} aria-hidden="true" />
          <p>실제 할인·적립 여부는 카드사 승인 결과와 가맹점 업종 분류에 따라 달라질 수 있어요.</p>
        </section>
      </div>
    </AppShell>
  );
}
