"use client";

/**
 * 고객의 결제별 놓친 혜택을 시간순으로 탐색하는 목록 화면이다.
 * 목록은 요약 정보만 사용하고 정책 근거는 상세 화면에서 별도로 불러온다.
 */
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { categoryIcon, dateLabel, won } from "@/lib/format";

export default function ReplaysPage() {
  const router = useRouter();
  const [selectedMonth, setSelectedMonth] = useState<string>();
  const [monthMenuOpen, setMonthMenuOpen] = useState(false);
  const { data, loading, error, refresh } = useResource(
    () => endpoints.replays(selectedMonth),
    [selectedMonth],
  );
  const shortMonth = data ? `${Number(data.selected_month.slice(5))}월` : "";
  const missedBenefit = data?.summary.monthly_missed_benefit_krw ?? 0;
  // 스타프렌즈 원본은 0~3번 포즈이므로, 화면의 1~4번 포즈를 한 칸씩 맞춘다.
  const kikiPose: 0 | 1 | 2 | 3 =
    missedBenefit <= 20_000 ? 2 : missedBenefit <= 50_000 ? 0 : missedBenefit <= 100_000 ? 1 : 3;
  const kikiMessage =
    missedBenefit <= 20_000
      ? "이번 달 혜택을 아주 꼼꼼히 챙기고 있어요."
      : missedBenefit <= 50_000
        ? "조금만 더 신경 쓰면 혜택을 더 챙길 수 있어요."
        : missedBenefit <= 100_000
          ? "사용 카드를 바꾸면 놓치는 혜택을 줄일 수 있어요."
          : "카드 사용 전략을 함께 다시 살펴볼까요?";

  return (
    <AppShell title="결제 속 혜택 찾기" action={<Search size={20} />}>
      {loading && <LoadingState />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="listPage">
          <section className="listSummary">
            <div className="replayHero">
              <div>
                <span>{shortMonth} 혜택 리플레이</span>
                <h1>
                  놓친 혜택
                  <strong>{won(missedBenefit)}</strong>
                </h1>
                <p>{kikiMessage}</p>
              </div>
              <StarFriend
                friend="kiki"
                pose={kikiPose}
                motion="action"
                className="replayHeroKiki"
              />
            </div>
          </section>

          <div className="listControls">
            <strong>살펴볼 결제</strong>
            <div className="replayMonthPicker">
              <button
                type="button"
                aria-expanded={monthMenuOpen}
                aria-haspopup="listbox"
                onClick={() => setMonthMenuOpen((open) => !open)}
              >
                {shortMonth} <ChevronDown size={15} />
              </button>
              {monthMenuOpen && (
                <div role="listbox" aria-label="결제 리플레이 월">
                  {data.available_months.map((month) => (
                    <button
                      type="button"
                      role="option"
                      aria-selected={month.value === data.selected_month}
                      key={month.value}
                      onClick={() => {
                        setSelectedMonth(month.value);
                        setMonthMenuOpen(false);
                      }}
                    >
                      {month.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <span aria-hidden="true" />
          </div>

          <section className="replayList">
            {data.items.map((item) => (
              <button
                type="button"
                key={item.id}
                onClick={() => router.push(`/workspace/replay/${item.id}`)}
              >
                <span className="replayListIcon">
                  {categoryIcon[item.merchant_category] || "₩"}
                </span>
                <div>
                  <small>{dateLabel(item.occurred_at)}</small>
                  <strong>{item.merchant_name}</strong>
                  <span>
                    {won(item.amount_krw)} 결제 · {item.origin_card.display_name}
                  </span>
                </div>
                <aside>
                  <small>아쉬웠던 혜택</small>
                  <strong>+{won(item.missed_benefit_krw)}</strong>
                  <ChevronRight size={17} />
                </aside>
              </button>
            ))}
          </section>
        </div>
      )}
    </AppShell>
  );
}
