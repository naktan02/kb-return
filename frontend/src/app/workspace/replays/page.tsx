"use client";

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
    <AppShell title="혜택 리플레이" action={<Search size={20} />}>
      {loading && <LoadingState />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="listPage">
          <section className="listSummary">
            <span>7월 누적</span>
            <h1>{won(data.summary.monthly_missed_benefit_krw)}</h1>
            <p>거래시점 KB국민카드 정책 대사로 확인된 추가 혜택이에요.</p>
          </section>

          <div className="listControls">
            <strong>결제 {data.items.length}건</strong>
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
                  <small>놓친 혜택</small>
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
