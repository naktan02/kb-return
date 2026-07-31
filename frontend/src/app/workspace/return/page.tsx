"use client";

/**
 * 로그인 직후 보이는 개인화 홈이다.
 * 최근 혜택, 누적 흐름, 지도·코치 다음 행동을 연결하되 모든 금액은
 * replays API가 확정한 계산 결과를 그대로 표시한다.
 */
import {
  ArrowUpRight,
  BarChart3,
  CreditCard,
  ChevronRight,
  Scale,
  Search,
} from "lucide-react";
import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import {
  type CSSProperties,
  type MouseEvent,
  type PointerEvent,
  useEffect,
  useRef,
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
  const quickRailRef = useRef<HTMLElement | null>(null);
  const quickRailPausedUntil = useRef(0);
  const quickRailDrag = useRef({
    active: false,
    moved: false,
    startX: 0,
    lastX: 0,
    scrollLeft: 0,
    timer: null as number | null,
  });
  const quickRailReady = Boolean(data);

  useEffect(() => {
    // 합성 결제가 백그라운드에서 추가될 수 있어 목록만 조용히 갱신한다.
    // 전체 로딩 화면을 다시 띄우지 않아 읽던 위치와 터치 흐름을 유지한다.
    const timer = window.setInterval(() => void refreshSilently(), 8_000);
    return () => window.clearInterval(timer);
  }, [refreshSilently]);

  useEffect(() => {
    const rail = quickRailRef.current;
    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    if (!quickRailReady || !rail || reducedMotion) return;

    const timer = window.setInterval(() => {
      if (document.hidden || Date.now() < quickRailPausedUntil.current) return;
      const buttons = Array.from(
        rail.querySelectorAll<HTMLButtonElement>(":scope > button"),
      );
      if (buttons.length < 2) return;
      const paddingLeft = Number.parseFloat(
        window.getComputedStyle(rail).paddingLeft,
      );
      const positions = buttons.map(
        (button) => button.offsetLeft - rail.offsetLeft - paddingLeft,
      );
      const currentIndex = positions.reduce(
        (nearest, position, index) =>
          Math.abs(position - rail.scrollLeft) <
          Math.abs(positions[nearest] - rail.scrollLeft)
            ? index
            : nearest,
        0,
      );
      const nextIndex = (currentIndex + 1) % buttons.length;
      rail.scrollTo({
        left: nextIndex === 0 ? 0 : positions[nextIndex],
        behavior: "smooth",
      });
    }, 3_600);
    return () => window.clearInterval(timer);
  }, [quickRailReady]);

  const pauseQuickRail = () => {
    quickRailPausedUntil.current = Date.now() + 8_000;
  };

  const startQuickRailDrag = (event: PointerEvent<HTMLElement>) => {
    pauseQuickRail();
    // 터치는 브라우저의 기본 스와이프·탭을 사용한다. 마우스만 직접 드래그를
    // 처리해 탭이 클릭으로 인식되지 않는 문제를 막는다.
    if (event.pointerType !== "mouse" || event.button !== 0) return;
    const rail = event.currentTarget;
    quickRailDrag.current = {
      active: false,
      moved: false,
      startX: event.clientX,
      lastX: event.clientX,
      scrollLeft: rail.scrollLeft,
      timer: window.setTimeout(() => {
        const drag = quickRailDrag.current;
        // 길게 누르는 동안 마우스가 조금 움직여도 시작 순간에 카드가 튀지
        // 않도록, 드래그가 실제 시작된 좌표를 새 기준점으로 잡는다.
        drag.active = true;
        drag.startX = drag.lastX;
        drag.scrollLeft = rail.scrollLeft;
        rail.classList.add("isDragging");
        rail.setPointerCapture(event.pointerId);
      }, 180),
    };
  };

  const moveQuickRailDrag = (event: PointerEvent<HTMLElement>) => {
    const drag = quickRailDrag.current;
    drag.lastX = event.clientX;
    if (!drag.active) return;
    const distance = event.clientX - drag.startX;
    if (Math.abs(distance) > 4) drag.moved = true;
    event.currentTarget.scrollLeft = drag.scrollLeft - distance;
  };

  const endQuickRailDrag = (event: PointerEvent<HTMLElement>) => {
    const drag = quickRailDrag.current;
    if (drag.timer !== null) {
      window.clearTimeout(drag.timer);
      drag.timer = null;
    }
    if (!drag.active) return;
    drag.active = false;
    event.currentTarget.classList.remove("isDragging");
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  const preventClickAfterRailDrag = (event: MouseEvent<HTMLElement>) => {
    if (!quickRailDrag.current.moved) return;
    event.preventDefault();
    event.stopPropagation();
    quickRailDrag.current.moved = false;
  };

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

          <section
            ref={quickRailRef}
            className="returnQuickRail"
            aria-label="혜택 바로가기"
            onPointerDown={startQuickRailDrag}
            onPointerMove={moveQuickRailDrag}
            onPointerUp={endQuickRailDrag}
            onPointerCancel={endQuickRailDrag}
            onClickCapture={preventClickAfterRailDrag}
            onFocusCapture={pauseQuickRail}
            onMouseEnter={pauseQuickRail}
            onWheel={pauseQuickRail}
          >
            <button type="button" onClick={() => router.push("/workspace/report/2026-07")}>
              <span><BarChart3 size={19} /></span>
              <div>
                <strong>월간 리포트</strong>
                <small>혜택 성적 확인</small>
              </div>
            </button>
            <button type="button" onClick={() => router.push("/workspace/cards")}>
              <span><CreditCard size={19} /></span>
              <div>
                <strong>카드 추천</strong>
                <small>내 소비에 맞는 카드</small>
              </div>
            </button>
            <button type="button" onClick={() => router.push("/workspace/report/2026-07#cohort-comparison")}>
              <span><Scale size={19} /></span>
              <div>
                <strong>지출 규모 비교</strong>
                <small>비슷한 지출과 비교</small>
              </div>
            </button>
            <button type="button" onClick={() => router.push("/workspace/benefit-guide")}>
              <span><Search size={19} /></span>
              <div>
                <strong>혜택 계산 기준</strong>
                <small>산정 방식 확인</small>
              </div>
            </button>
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
                <span>최근 놓친 혜택</span>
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
                      {dateLabel(item.occurred_at)} · {won(item.amount_krw)} · {item.top_card_name}
                    </small>
                  </div>
                  <em>+{won(item.missed_benefit_krw)}</em>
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
