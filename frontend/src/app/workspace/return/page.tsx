"use client";

/**
 * 로그인 직후 보이는 개인화 홈이다.
 * 최근 혜택, 누적 흐름, 지도·코치 다음 행동을 연결하되 모든 금액은
 * replays API가 확정한 계산 결과를 그대로 표시한다.
 */
import {
  ArrowUpRight,
  Bell,
  ChevronRight,
  CircleCheck,
  Info,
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
    // 합성 결제가 백그라운드에서 추가될 수 있어 목록만 조용히 갱신한다.
    // 전체 로딩 화면을 다시 띄우지 않아 읽던 위치와 터치 흐름을 유지한다.
    const timer = window.setInterval(() => void refreshSilently(), 8_000);
    return () => window.clearInterval(timer);
  }, [refreshSilently]);

  return (
    <AppShell action={<Bell size={20} />}>
      {loading && (
        <LoadingState label="KB Re:Turn이 이번 달 혜택을 모으고 있어요" />
      )}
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
              <ProgressRing value={data.summary.benefit_capture_rate} label="챙긴 비율" />
            </div>
            <div className="returnHeroBottom">
              <span>
                <CircleCheck size={16} />
                우와, 지난달보다 16%p 더 잘 챙겼어요
              </span>
              <button
                type="button"
                onClick={() => router.push("/workspace/report/2026-07")}
              >
                이번 달 이야기 <ChevronRight size={16} />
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
                <span>{user.name}님의 소비 이야기</span>
                <strong>
                  {user.age_band} {user.gender} · {user.job}
                </strong>
                <small>{user.lifestyle_summary}</small>
              </div>
              <button type="button" onClick={() => router.push("/login")}>
                변경
              </button>
            </section>
          )}

          <motion.section
            className="todayBriefing"
            initial={{ opacity: 0, y: 22 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
          >
            <div className="todayBriefingHead">
              <span>오늘은 어떤 혜택을 챙겨 볼까요?</span>
              <small>KB Re:Turn이 먼저 골라 왔어요</small>
            </div>
            <button
              className="todayBriefingPrimary"
              type="button"
              onClick={() => router.push(data.briefing.primary_action.href)}
            >
              <span className="briefingShard" aria-hidden="true">
                <Sparkles size={19} />
              </span>
              <div>
                <small>{data.briefing.primary_action.eyebrow}</small>
                <strong>{data.briefing.primary_action.title}</strong>
                <p>{data.briefing.primary_action.body}</p>
              </div>
              <span className="briefingCta">
                {data.briefing.primary_action.cta_label}
                <ArrowUpRight size={17} />
              </span>
            </button>
            <div className="briefingActionRail">
              {data.briefing.actions.slice(1).map((action) => (
                <button
                  type="button"
                  key={`${action.kind}-${action.href}`}
                  onClick={() => router.push(action.href)}
                >
                  <span>{action.eyebrow}</span>
                  <strong>{action.title}</strong>
                  <ChevronRight size={18} />
                </button>
              ))}
            </div>
          </motion.section>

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
                <span>여기에도 혜택이 숨어 있었어요</span>
                <strong>
                  {data.items[0].top_card_name} 이용 시{" "}
                  <em>+{won(data.items[0].missed_benefit_krw)}</em>
                </strong>
                <small>
                  {data.items[0].merchant_name} ·{" "}
                  {data.items[0].origin_card.display_name} ·{" "}
                  {dateLabel(data.items[0].occurred_at)}
                </small>
              </div>
              <ArrowUpRight size={21} />
            </motion.button>
          )}

          <section className="returnSection">
            <div className="sectionTitleRow">
              <div>
                <span>이번 달 혜택 찾기</span>
                <h2>지나간 결제도 하나씩 열어 볼까요?</h2>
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

          <div className="dataTrust">
            <Info size={15} />
            <span>하나씩 살펴보면 다음 결제에서 더 알맞은 카드를 고를 수 있어요.</span>
          </div>

          <section className="returnFinalPrompt">
            <Sparkles size={22} />
            <h2>다음 달 혜택도 같이 준비해 볼까요?</h2>
            <button type="button" onClick={() => router.push("/workspace/coach")}>
              KB Re:Turn과 계획 세우기
            </button>
          </section>
        </div>
      )}
    </AppShell>
  );
}
