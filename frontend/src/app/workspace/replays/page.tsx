"use client";

/**
 * 고객의 결제별 놓친 혜택을 시간순으로 탐색하는 목록 화면이다.
 * 목록은 요약 정보만 사용하고 정책 근거는 상세 화면에서 별도로 불러온다.
 */
import { ChevronRight, Filter, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/app-shell";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { categoryIcon, dateLabel, won } from "@/lib/format";

export default function ReplaysPage() {
  const router = useRouter();
  const { data, loading, error, refresh } = useResource(endpoints.replays, []);

  return (
    <AppShell title="결제 속 혜택 찾기" action={<Search size={20} />}>
      {loading && <LoadingState />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="listPage">
          <section className="listSummary">
            <span>7월 누적</span>
            <h1>{won(data.summary.monthly_missed_benefit_krw)}</h1>
            <p>지난 결제 속에서 새로 찾아낸 혜택이에요.</p>
          </section>

          <div className="listControls">
            <strong>살펴볼 결제 {data.items.length}건</strong>
            <button type="button">
              <Filter size={16} /> 전체
            </button>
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
