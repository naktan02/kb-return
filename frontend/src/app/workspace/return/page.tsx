"use client";

import {
  ArrowUpRight,
  Bell,
  ChevronRight,
  CircleCheck,
  Info,
  MapPin,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { ErrorState, LoadingState } from "@/components/loading";
import { ProgressRing } from "@/components/progress-ring";
import { useResource } from "@/hooks/use-resource";
import { endpoints, getStoredUser } from "@/lib/api";
import { categoryIcon, dateLabel, won } from "@/lib/format";

export default function ReturnHome() {
  const router = useRouter();
  const { data, loading, error, refresh, refreshSilently } = useResource(
    endpoints.replays,
    [],
  );
  const user = getStoredUser();

  useEffect(() => {
    const timer = window.setInterval(() => void refreshSilently(), 8_000);
    return () => window.clearInterval(timer);
  }, [refreshSilently]);

  return (
    <AppShell action={<Bell size={20} />}>
      {loading && <LoadingState label="이번 달 혜택을 맞추고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="returnPage">
          <section className="returnHero">
            <div className="returnHeroTop">
              <div>
                <p>{user?.name || "고객"}님의 7월 Re:Turn</p>
                <h1>
                  놓친 혜택
                  <strong>{won(data.summary.monthly_missed_benefit_krw)}</strong>
                </h1>
              </div>
              <ProgressRing value={data.summary.benefit_capture_rate} label="포착률" />
            </div>
            <div className="returnHeroBottom">
              <span>
                <CircleCheck size={16} />
                지난달보다 16%p 더 잘 챙겼어요
              </span>
              <button
                type="button"
                onClick={() => router.push("/workspace/report/2026-07")}
              >
                월간 성적표 <ChevronRight size={16} />
              </button>
            </div>
            <StarFriend
              friend="bibi"
              pose={1}
              motion="care"
              className="returnCoach"
            />
            <i className="benefitShard shardOne" />
            <i className="benefitShard shardTwo" />
          </section>

          {user?.synthetic_activity_enabled && (
            <section className="scenarioLiveStrip" aria-live="polite">
              <span className="scenarioLivePulse" aria-hidden="true" />
              <div>
                <span>{user.scenario_name} · AI 시나리오 진행 중</span>
                <strong>
                  {user.age_band} {user.gender} · {user.job}
                </strong>
                <small>
                  AI가 소비 맥락을 선택하고 규칙 엔진이 거래·혜택을 확정해요
                </small>
              </div>
              <button type="button" onClick={() => router.push("/login")}>
                변경
              </button>
            </section>
          )}

          {data.items[0] && (
            <motion.button
              className="latestReplay"
              type="button"
              onClick={() => router.push(`/workspace/replay/${data.items[0].id}`)}
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.12 }}
            >
              <div className="latestReplayIcon">
                <RotateCcw size={22} />
              </div>
              <div className="latestReplayCopy">
                <span>방금 놓친 혜택을 찾았어요</span>
                <strong>
                  {data.items[0].top_card_name}였다면{" "}
                  <em>+{won(data.items[0].missed_benefit_krw)}</em>
                </strong>
                <small>
                  {data.items[0].merchant_name} ·{" "}
                  {data.items[0].synthetic ? "AI 시나리오 봇" : data.items[0].issuer_code} ·{" "}
                  {dateLabel(data.items[0].occurred_at)}
                </small>
              </div>
              <ArrowUpRight size={21} />
            </motion.button>
          )}

          <section className="returnSection">
            <div className="sectionTitleRow">
              <div>
                <span>이번 달 리플레이</span>
                <h2>{data.summary.replay_count}번의 선택을 다시 봤어요</h2>
              </div>
              <button type="button" onClick={() => router.push("/workspace/replays")}>
                전체 <ChevronRight size={17} />
              </button>
            </div>
            <div className="replayTimeline">
              {data.items.map((item, index) => (
                <button
                  type="button"
                  key={item.id}
                  onClick={() => router.push(`/workspace/replay/${item.id}`)}
                >
                  <span className="timelineDot">
                    {categoryIcon[item.merchant_category] || "₩"}
                  </span>
                  <div>
                    <strong>{item.merchant_name}</strong>
                    <small>
                      {won(item.amount_krw)} · {item.top_card_name}
                    </small>
                  </div>
                  <em>+{won(item.missed_benefit_krw)}</em>
                  {index < data.items.length - 1 && <i />}
                </button>
              ))}
            </div>
          </section>

          <section className="nextActionStrip">
            <div className="nextActionIcon">
              <MapPin size={22} />
            </div>
            <div>
              <span>다음 결제는 미리 챙겨요</span>
              <strong>주변 가맹점에서 쓸 카드를 확인하세요</strong>
            </div>
            <button type="button" onClick={() => router.push("/workspace/map")}>
              지도 열기
            </button>
          </section>

          <div className="dataTrust">
            <Info size={15} />
            <span>
              거래시점 정책과 실제 수혜액을 비교했어요. 추정한 경쟁사 혜택은
              사용하지 않습니다.
            </span>
          </div>

          <button
            className="catalogLink"
            type="button"
            onClick={() => router.push("/workspace/cards")}
          >
            <div>
              <span>정책 기준일 2026.07.29</span>
              <strong>검수된 KB국민카드 30종 보기</strong>
            </div>
            <ChevronRight size={20} />
          </button>

          <section className="returnFinalPrompt">
            <Sparkles size={22} />
            <h2>다음 달에는 얼마나 돌려받을 수 있을까요?</h2>
            <button type="button" onClick={() => router.push("/workspace/coach")}>
              소비계획 시뮬레이션
            </button>
          </section>
        </div>
      )}
    </AppShell>
  );
}
