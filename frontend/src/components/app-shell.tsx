"use client";

/**
 * 로그인 이후 모든 업무 화면이 공유하는 모바일 앱 골격이다.
 * 상단 제목과 하단 5개 탐색의 위치를 고정하고, 현재 경로에 맞는 활성 상태와
 * 안전영역 패딩을 한 곳에서 관리해 페이지마다 하단바가 뜨는 현상을 막는다.
 */
import {
  Bell,
  Bot,
  Compass,
  Home,
  MapPinned,
  Menu,
  RotateCcw,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ensureDemoSession } from "@/lib/api";
import { KBBrand, StarFriend } from "./brand";
import { LoadingState } from "./loading";

// 브라우저 저장소를 사용하지 않고 현재 문서가 살아 있는 동안만 닫힘을 기억한다.
// 전체 새로고침으로 모듈이 다시 로드되면 안내도 다시 나타난다.
let coachNudgeDismissedForPageLoad = false;

const nav = [
  { href: "/workspace/return", label: "리턴", icon: Home },
  { href: "/workspace/replays", label: "리플레이", icon: RotateCcw },
  { href: "/workspace/navigator", label: "내비게이터", icon: Compass },
  { href: "/workspace/map", label: "지도", icon: MapPinned },
  { href: "/workspace/coach", label: "코치", icon: Bot },
];

// 탭을 누른 직후 화면이 번쩍 바뀌지 않도록 서비스가 다음 화면을 준비하는
// 짧은 시간을 의도적으로 보여준다. 체감 지연이 되지 않는 범위에서 모션을 읽을
// 수 있는 길이로 고정해 빠른 API 응답에서도 전환 경험을 동일하게 만든다.
const TAB_TRANSITION_DELAY_MS = 720;

export function AppShell({
  children,
  title: _title,
  back: _back,
  action: _action,
}: {
  children: React.ReactNode;
  title?: string;
  back?: boolean;
  action?: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [showCoachNudge, setShowCoachNudge] = useState(false);
  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [showNotification, setShowNotification] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const tabTransitionTimer = useRef<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function ensureSession() {
      try {
        // workspace URL로 바로 들어온 새 탭도 별도 인증 폼 없이 열리도록 저장된
        // 토큰이 없을 때만 기본 합성 세션을 만든다.
        await ensureDemoSession();
        if (!cancelled) setReady(true);
      } catch (error) {
        if (!cancelled) {
          setAuthError(
            error instanceof Error ? error.message : "서비스 연결을 시작하지 못했습니다.",
          );
        }
      }
    }
    void ensureSession();
    return () => {
      // 세션 생성 응답이 페이지 이탈 뒤 도착해 상태를 갱신하지 않게 한다.
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    // 코치 화면에서는 이미 목적을 달성했으므로 말풍선을 띄우지 않는다.
    // 닫기 상태는 메모리에만 두어 새로고침하면 다시 안내할 수 있게 한다.
    if (
      !ready ||
      pathname === "/workspace/coach" ||
      coachNudgeDismissedForPageLoad
    ) {
      setShowCoachNudge(false);
      return;
    }
    const timer = window.setTimeout(() => setShowCoachNudge(true), 850);
    return () => window.clearTimeout(timer);
  }, [pathname, ready]);

  useEffect(
    () => () => {
      if (tabTransitionTimer.current !== null) {
        window.clearTimeout(tabTransitionTimer.current);
      }
    },
    [],
  );

  useEffect(() => {
    // 메뉴와 검색은 현재 앱 프레임을 덮는 모달이므로 배경 스크롤을 멈춘다.
    // Escape 키도 닫기 버튼·배경 터치와 같은 결과를 내도록 해 PC 접근성을 맞춘다.
    if (!menuOpen && !searchOpen) return;

    const previousOverflow = document.body.style.overflow;
    const closeHeaderLayer = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setMenuOpen(false);
      setSearchOpen(false);
    };

    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", closeHeaderLayer);

    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", closeHeaderLayer);
    };
  }, [menuOpen, searchOpen]);

  const dismissCoachNudge = () => {
    coachNudgeDismissedForPageLoad = true;
    setShowCoachNudge(false);
  };

  const moveToTab = (href: string) => {
    if (href === pathname || pendingHref) return;

    setShowCoachNudge(false);
    setPendingHref(href);
    tabTransitionTimer.current = window.setTimeout(() => {
      tabTransitionTimer.current = null;
      router.push(href);
    }, TAB_TRANSITION_DELAY_MS);
  };

  const moveFromMenu = (href: string) => {
    setMenuOpen(false);
    router.push(href);
  };

  if (!ready) {
    // 인증 확인 전에 헤더·하단바를 먼저 그리면 레이아웃이 순간 이동하므로
    // 공통 로딩 상태 뒤 셸 전체를 한 번에 표시한다.
    return (
      <main className="standaloneLoading">
        {authError ? (
          <div className="errorState">
            <strong>{authError}</strong>
            <button type="button" onClick={() => window.location.reload()}>
              다시 시도
            </button>
          </div>
        ) : (
          <LoadingState label="KB Re:Turn에 안전하게 연결하고 있어요" />
        )}
      </main>
    );
  }

  return (
    <div className="appCanvas">
      <header className="appHeader">
        <div className="appHeaderInner">
          <button
            className="headerBrandButton"
            type="button"
            onClick={() => router.push("/workspace/return")}
            aria-label="KB Re:Turn 프로토타입 시연 홈으로 이동"
          >
            <KBBrand label="KB Re:Turn 프로토타입 시연" />
          </button>
          <div className="appHeaderAction">
            <span className="headerIconDecor" aria-hidden="true">
              <Sparkles size={19} aria-hidden="true" />
            </span>
            <button
              className="headerIconButton"
              type="button"
              onClick={() => setShowNotification(true)}
              aria-label="알림"
            >
              <Bell size={19} aria-hidden="true" />
            </button>
            <button
              className="headerIconButton"
              type="button"
              onClick={() => setSearchOpen(true)}
              aria-label="카드 검색"
            >
              <Search size={19} aria-hidden="true" />
            </button>
            <button
              className="headerIconButton"
              type="button"
              onClick={() => setMenuOpen(true)}
              aria-label="전체 메뉴"
            >
              <Menu size={20} aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      <AnimatePresence>
        {searchOpen && (
          <motion.div
            className="headerSearchLayer"
            role="dialog"
            aria-modal="true"
            aria-label="KB 카드 검색"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <button className="headerSearchBackdrop" type="button" onClick={() => setSearchOpen(false)} aria-label="검색 닫기" />
            <motion.form
              className="headerSearchPanel"
              initial={{ opacity: 0, y: -12, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -12, scale: 0.98 }}
              onSubmit={(event) => {
                event.preventDefault();
                const query = searchQuery.trim();
                setSearchOpen(false);
                router.push(`/workspace/cards?tab=catalog${query ? `&q=${encodeURIComponent(query)}` : ""}`);
              }}
            >
              <Search size={19} aria-hidden="true" />
              <input
                autoFocus
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="카드명 또는 혜택 분야 검색"
                aria-label="카드명 또는 혜택 분야"
              />
              <button type="button" onClick={() => setSearchOpen(false)} aria-label="검색 닫기"><X size={18} /></button>
            </motion.form>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showNotification && (
          <motion.div
            className="headerNotice"
            role="status"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
          >
            <span>새로운 혜택 알림이 없어요.</span>
            <button type="button" onClick={() => setShowNotification(false)} aria-label="알림 닫기">
              <X size={15} />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {menuOpen && (
          <motion.div
            className="appMenuLayer"
            role="dialog"
            aria-modal="true"
            aria-label="전체 메뉴"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <button className="appMenuBackdrop" type="button" onClick={() => setMenuOpen(false)} aria-label="전체 메뉴 닫기" />
            <motion.aside
              className="appMenuSheet"
              initial={{ x: "100%" }}
              animate={{ x: 0 }}
              exit={{ x: "100%" }}
              transition={{ type: "spring", stiffness: 360, damping: 34 }}
            >
              <div className="appMenuHead">
                <KBBrand label="KB Re:Turn 프로토타입 시연" />
                <button className="headerIconButton" type="button" onClick={() => setMenuOpen(false)} aria-label="전체 메뉴 닫기">
                  <X size={21} />
                </button>
              </div>

              <section className="appMenuSection">
                <h2>내 Re:Turn</h2>
                <button type="button" onClick={() => moveFromMenu("/workspace/report/2026-07")}>이번 달 혜택 리포트</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/replays")}>결제 리플레이</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/report/2026-07#cohort-comparison")}>또래·비슷한 지출 규모 비교</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/navigator")}>보유 카드·결제수단 관리</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/cards")}>카드 교체·추가 발급 추천</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/cards?tab=catalog")}>전체 KB카드 둘러보기</button>
              </section>

              <section className="appMenuSection">
                <h2>내 정보</h2>
                <button type="button" onClick={() => moveFromMenu("/login")}>로그인 정보 변경</button>
                <button type="button" onClick={() => moveFromMenu("/login")}>소비 프로필 변경</button>
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    setShowNotification(true);
                  }}
                >
                  알림 설정
                </button>
              </section>

              <section className="appMenuSection">
                <h2>서비스 안내</h2>
                <button type="button" onClick={() => moveFromMenu("/workspace/benefit-guide")}>혜택 계산 기준</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/report/2026-07")}>비교 기준 및 데이터 출처</button>
                <button type="button" onClick={() => moveFromMenu("/login")}>개인정보·데이터 관리</button>
              </section>
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence mode="wait">
        <motion.main
          key={pathname}
          className="appMain"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.22, ease: [0.2, 0.8, 0.2, 1] }}
        >
          {children}
        </motion.main>
      </AnimatePresence>

      <AnimatePresence>
        {pendingHref && (
          <motion.div
            className="tabTransitionLoading"
            aria-busy="true"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <LoadingState label="KB Re:Turn이 다음 혜택을 찾아주고 있어요" />
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showCoachNudge && (
          <motion.aside
            className="coachNudge"
            aria-label="AI 혜택 코치 안내"
            initial={{ opacity: 0, y: 18, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.97 }}
            transition={{ type: "spring", stiffness: 360, damping: 27 }}
          >
            <StarFriend
              friend="bibi"
              pose={1}
              motion="care"
              className="coachNudgeFriend"
            />
            <div className="coachNudgeBubble">
              <button
                type="button"
                className="coachNudgeAction"
                onClick={() => {
                  coachNudgeDismissedForPageLoad = true;
                  setShowCoachNudge(false);
                  router.push("/workspace/coach");
                }}
              >
                <span>어떤 카드가 좋을까요?</span>
                <strong>Re:Turn과 알아보기</strong>
              </button>
              <button
                type="button"
                className="coachNudgeClose"
                onClick={dismissCoachNudge}
                aria-label="코치 안내 닫기"
              >
                <X size={16} />
              </button>
            </div>
          </motion.aside>
        )}
      </AnimatePresence>

      <nav className="bottomNav" aria-label="주요 메뉴">
        {nav.map((item) => {
          const Icon = item.icon;
          const active =
            pendingHref === item.href ||
            pathname === item.href ||
            (item.href === "/workspace/replays" && pathname.startsWith("/workspace/replay/"));
          return (
            <button
              type="button"
              className={active ? "active" : ""}
              key={item.href}
              onClick={() => moveToTab(item.href)}
              disabled={pendingHref !== null}
              aria-current={active ? "page" : undefined}
            >
              <Icon size={21} strokeWidth={active ? 2.4 : 1.8} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
