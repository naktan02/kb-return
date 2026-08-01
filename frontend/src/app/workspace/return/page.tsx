"use client";

/**
 * 로그인 직후 보이는 개인화 홈이다.
 * 최근 혜택, 누적 흐름, 지도·코치 다음 행동을 연결하되 모든 금액은
 * replays API가 확정한 계산 결과를 그대로 표시한다.
 */
import { ArrowUpRight, ChevronRight } from "lucide-react";
import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import {
  type CSSProperties,
  useEffect,
} from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { endpoints, getStoredUser } from "@/lib/api";
import {
  cohortEncouragement,
  normalizeCohortPercentile,
} from "@/lib/cohort-ranking";
import { categoryIcon, dateLabel, won } from "@/lib/format";

const PROFILE_FULL_NAMES = {
  young_professional: "김국민",
  family_manager: "박준호",
  global_nomad: "이유진",
  active_local: "최영수",
} as const;

export default function ReturnHome() {
  const router = useRouter();
  const { data, loading, error, refresh, refreshSilently } = useResource(
    endpoints.replays,
    [],
  );
  const user = getStoredUser();
  const customerFullName = user
    ? PROFILE_FULL_NAMES[user.scenario_code] ?? user.name
    : "고객";
  const cohortPercentile = normalizeCohortPercentile(
    user?.cohort_percentile,
  );
  const cohortLabel = [user?.age_band, user?.gender]
    .filter(Boolean)
    .join(" ");
  const cohortMessage = cohortEncouragement(cohortPercentile);
  useEffect(() => {
    // 합성 결제가 백그라운드에서 추가될 수 있어 목록만 조용히 갱신한다.
    // 전체 로딩 화면을 다시 띄우지 않아 읽던 위치와 터치 흐름을 유지한다.
    const timer = window.setInterval(() => void refreshSilently(), 8_000);
    return () => window.clearInterval(timer);
  }, [refreshSilently]);

  return (
    <AppShell>
      {loading && (
        <LoadingState label="KB Re:Turn이 이번 달 혜택을 모으고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="returnPage">
          <section className="returnHero">
            <div className="returnHeroTop">
              <div>
                <p>{customerFullName}님의 이번 달 혜택</p>
                <h1>
                  이번 달 받은 혜택
                  <motion.strong
                    key={data.summary.monthly_captured_benefit_krw}
                    initial={{ opacity: 0, y: 13, scale: 0.96 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    transition={{
                      type: "spring",
                      stiffness: 330,
                      damping: 24,
                    }}
                  >
                    {won(data.summary.monthly_captured_benefit_krw)}
                  </motion.strong>
                </h1>
              </div>
              <motion.div
                className="cohortRankRing"
                style={
                  {
                    "--rank-progress": `${(100 - cohortPercentile) * 3.6}deg`,
                  } as CSSProperties
                }
                initial={{ opacity: 0, scale: 0.76, rotate: -12 }}
                animate={{ opacity: 1, scale: 1, rotate: 0 }}
                transition={{
                  delay: 0.12,
                  type: "spring",
                  stiffness: 250,
                  damping: 21,
                }}
                aria-label={`${cohortLabel} 그룹 혜택 순위 상위 ${cohortPercentile}%`}
              >
                <div>
                  <span>상위</span>
                  <strong>{cohortPercentile}%</strong>
                </div>
              </motion.div>
            </div>
            <div className="returnHeroBottom">
              <div>
                <strong>
                  {cohortLabel} 그룹 중 상위 {cohortPercentile}%예요.
                </strong>
                <span>{cohortMessage}</span>
              </div>
              <button
                type="button"
                onClick={() => router.push("/workspace/report/2026-07")}
              >
                월간 리포트 <ChevronRight size={16} />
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

          <section className="todayBriefing">
            <button
              className="todayBriefingPrimary"
              type="button"
              onClick={() => router.push(data.briefing.primary_action.href)}
            >
              <div className="briefingVisualPair">
                {data.briefing.primary_action.card_code && (
                  <CardVisual
                    name={data.briefing.primary_action.card_name || "KB국민카드"}
                    code={data.briefing.primary_action.card_code}
                    imageUrl={data.briefing.primary_action.card_image_url}
                    accent={data.briefing.primary_action.card_accent || undefined}
                    size="small"
                  />
                )}
                <StarFriend
                  friend="kiki"
                  pose={1}
                  motion="action"
                  className="briefingFriend"
                />
              </div>
              <div className="briefingCopy">
                <small>{data.briefing.primary_action.eyebrow}</small>
                <strong>{data.briefing.primary_action.title}</strong>
                {data.briefing.primary_action.body && (
                  <p>{data.briefing.primary_action.body}</p>
                )}
              </div>
              <span className="briefingCta">
                {data.briefing.primary_action.cta_label}
                <ArrowUpRight size={17} />
              </span>
            </button>
          </section>

          <section className="returnSection recentBenefits">
            <div className="sectionTitleRow">
              <div>
                <span>최근 결제 내역</span>
                <h2>결제 내역을 확인해 보세요</h2>
              </div>
              <button type="button" onClick={() => router.push("/workspace/replays")}>
                전체 <ChevronRight size={17} />
              </button>
            </div>
            <div className="replayTimeline">
              {data.items.slice(0, 4).map((item, index) => (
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
                      {dateLabel(item.occurred_at)} · {item.top_card_name}
                    </small>
                  </div>
                  <em className="replayPaymentAmount">{won(item.amount_krw)}</em>
                  {index < Math.min(data.items.length, 4) - 1 && <i />}
                </button>
              ))}
            </div>
          </section>
        </div>
      )}
    </AppShell>
  );
}
