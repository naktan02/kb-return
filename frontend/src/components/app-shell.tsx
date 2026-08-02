"use client";

/**
 * 로그인 이후 모든 업무 화면이 공유하는 모바일 앱 골격이다.
 * 상단 제목과 하단 5개 탐색의 위치를 고정하고, 현재 경로에 맞는 활성 상태와
 * 안전영역 패딩을 한 곳에서 관리해 페이지마다 하단바가 뜨는 현상을 막는다.
 */
import {
  ArrowLeft,
  Bell,
  Bot,
  ChevronRight,
  Clock3,
  Compass,
  Home,
  LogOut,
  MapPinned,
  Menu,
  RotateCcw,
  Search,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { clearSession, endpoints, ensureDemoSession } from "@/lib/api";
import {
  findCardCandidates,
  normalizeSearchTerm,
  relatedSearchTerms,
  SEARCH_KEYWORDS,
} from "@/lib/search-catalog";
import type { CardSummary } from "@/lib/types";
import { KBBrand, StarFriend } from "./brand";
import { CardVisual } from "./card-visual";
import { ErrorState, LoadingState } from "./loading";
import { SimulationFrame } from "./simulation-frame";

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

const SEARCH_DESTINATIONS = [
  {
    label: "보유 카드 혜택 확인",
    description: "다음 달 혜택까지 얼마나 남았는지 확인해요.",
    keywords: "실적 보유 카드 다음 달 혜택 내비게이터",
    href: "/workspace/navigator",
  },
  {
    label: "주변 혜택 찾기",
    description: "지금 있는 곳 주변의 혜택처를 살펴봐요.",
    keywords: "지도 가맹점 카페 편의점 주변",
    href: "/workspace/map",
  },
  {
    label: "지난 결제 살펴보기",
    description: "결제마다 더 챙길 수 있었던 혜택을 확인해요.",
    keywords: "리플레이 결제 지난 혜택",
    href: "/workspace/replays",
  },
  {
    label: "Re:Turn과 카드 알아보기",
    description: "예정된 소비에 잘 맞는 카드를 물어보세요.",
    keywords: "AI 코치 소비 계획 추천",
    href: "/workspace/coach",
  },
] as const;

const DEFAULT_RECENT_SEARCHES = ["커피", "대중교통", "KB Pay"];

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
  const [searchCards, setSearchCards] = useState<CardSummary[]>([]);
  const [searchCardsLoading, setSearchCardsLoading] = useState(false);
  const [searchCardsLoaded, setSearchCardsLoaded] = useState(false);
  const [searchCardsError, setSearchCardsError] = useState(false);
  const [searchReloadToken, setSearchReloadToken] = useState(0);
  const [recentSearches, setRecentSearches] = useState(
    DEFAULT_RECENT_SEARCHES,
  );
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

  useEffect(() => {
    if (!searchOpen || searchCardsLoaded) return;

    let active = true;
    setSearchCardsLoading(true);
    endpoints
      .cards()
      .then((response) => {
        if (active) {
          setSearchCards(response.items);
          setSearchCardsError(false);
        }
      })
      .catch(() => {
        // 검색 화면 자체는 메뉴 바로가기와 추천 검색어로 계속 사용할 수 있다.
        // 상품 목록만 조용히 비워 네트워크 오류가 전체 탐색을 막지 않게 한다.
        if (active) {
          setSearchCards([]);
          setSearchCardsError(true);
        }
      })
      .finally(() => {
        if (active) {
          setSearchCardsLoaded(true);
          setSearchCardsLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [searchCardsLoaded, searchOpen, searchReloadToken]);

  const normalizedSearchQuery = normalizeSearchTerm(searchQuery);
  const cardCandidates = findCardCandidates(
    searchCards,
    normalizedSearchQuery,
  );
  const relatedTerms = relatedSearchTerms(
    searchCards,
    normalizedSearchQuery,
  );
  const destinationCandidates = SEARCH_DESTINATIONS.filter((destination) => {
    if (!normalizedSearchQuery) return true;
    return normalizeSearchTerm(
      `${destination.label} ${destination.description} ${destination.keywords}`,
    ).includes(normalizedSearchQuery);
  });

  const closeSearch = () => {
    setSearchOpen(false);
    setSearchQuery("");
  };

  const retrySearchCards = () => {
    setSearchCardsError(false);
    setSearchCardsLoaded(false);
    setSearchReloadToken((current) => current + 1);
  };

  const chooseSearchTerm = (term: string) => {
    setSearchQuery(term);
    if (searchCardsError) retrySearchCards();
  };

  const moveFromSearch = (href: string) => {
    closeSearch();
    router.push(href);
  };

  const submitSearch = (value = searchQuery) => {
    const query = value.trim();
    if (query) {
      setRecentSearches((current) => [
        query,
        ...current.filter((item) => item !== query),
      ].slice(0, 4));
    }
    closeSearch();
    router.push(
      `/workspace/cards?tab=catalog${
        query ? `&q=${encodeURIComponent(query)}` : ""
      }`,
    );
  };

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

  const logoutToHome = () => {
    // 소개 화면으로 돌아간 뒤 이전 사용자의 체험 데이터가 다시 노출되지 않도록
    // 브라우저에 보관한 인증 정보와 프로필을 함께 정리한다.
    clearSession();
    setMenuOpen(false);
    router.push("/");
  };

  if (!ready) {
    // 인증 확인 전에 헤더·하단바를 먼저 그리면 레이아웃이 순간 이동하므로
    // 공통 로딩 상태 뒤 셸 전체를 한 번에 표시한다.
    return (
      <SimulationFrame>
        <main className="standaloneLoading">
          {authError ? (
            <ErrorState
              message={authError}
              retry={() => window.location.reload()}
            />
          ) : (
            <LoadingState label="KB Re:Turn에 안전하게 연결하고 있어요" />
          )}
        </main>
      </SimulationFrame>
    );
  }

  return (
    <SimulationFrame>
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
              onClick={() => {
                if (searchCardsError) retrySearchCards();
                setSearchOpen(true);
              }}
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
            aria-label="KB Re:Turn 통합 검색"
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 10 }}
            transition={{ duration: 0.22, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <header className="searchScreenHeader">
              <button
                className="searchScreenBack"
                type="button"
                onClick={closeSearch}
                aria-label="검색 닫기"
              >
                <ArrowLeft size={21} />
              </button>
              <form
                className="headerSearchPanel"
                role="search"
                onSubmit={(event) => {
                  event.preventDefault();
                  submitSearch();
                }}
              >
                <Search size={19} aria-hidden="true" />
                <input
                  autoFocus
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="카드나 혜택을 찾아보세요"
                  aria-label="카드 또는 혜택 검색"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery("")}
                    aria-label="검색어 지우기"
                  >
                    <X size={17} />
                  </button>
                )}
              </form>
            </header>

            <div className="searchScreenBody">
              <section className="searchScreenIntro">
                <span>KB Re:Turn 검색</span>
                <h1>
                  {normalizedSearchQuery
                    ? "찾고 있는 혜택과 가까운 결과예요"
                    : "어떤 혜택을 찾고 있나요?"}
                </h1>
              </section>

              <section className="searchRelated">
                <div className="searchSectionTitle">
                  <h2>
                    {normalizedSearchQuery ? "연관 검색어" : "추천 검색어"}
                  </h2>
                </div>
                <div className="searchKeywordRail">
                  {(normalizedSearchQuery
                    ? relatedTerms
                    : SEARCH_KEYWORDS
                  ).map((term) => (
                    <button
                      type="button"
                      key={term}
                      onClick={() => chooseSearchTerm(term)}
                    >
                      {term}
                    </button>
                  ))}
                </div>
              </section>

              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  className="searchResultCanvas"
                  key={normalizedSearchQuery || "recommended"}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.2 }}
                >
                  {!normalizedSearchQuery && (
                    <section className="searchRecent">
                      <div className="searchSectionTitle">
                        <h2>최근 검색</h2>
                      </div>
                      <div className="searchRecentList">
                        {recentSearches.map((term) => (
                          <button
                            type="button"
                            key={term}
                            onClick={() => chooseSearchTerm(term)}
                          >
                            <Clock3 size={16} />
                            <span>{term}</span>
                            <ChevronRight size={16} />
                          </button>
                        ))}
                      </div>
                    </section>
                  )}

                  {destinationCandidates.length > 0 && (
                    <section className="searchDestinations">
                      <div className="searchSectionTitle">
                        <h2>바로가기</h2>
                      </div>
                      <div className="searchDestinationList">
                        {destinationCandidates.map((destination, index) => (
                          <motion.button
                            type="button"
                            key={destination.href}
                            onClick={() => moveFromSearch(destination.href)}
                            initial={{ opacity: 0, x: -8 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ delay: index * 0.035 }}
                          >
                            <div>
                              <strong>{destination.label}</strong>
                              <span>{destination.description}</span>
                            </div>
                            <ChevronRight size={18} />
                          </motion.button>
                        ))}
                      </div>
                    </section>
                  )}

                  {normalizedSearchQuery && (
                    <section className="searchCardResults">
                      <div className="searchSectionTitle">
                        <h2>카드 후보</h2>
                        {!searchCardsLoading && (
                          <span>{cardCandidates.length}개</span>
                        )}
                      </div>
                      {searchCardsLoading ? (
                        <div
                          className="searchResultLoading"
                          role="status"
                          aria-label="카드 후보를 찾고 있어요"
                        >
                          <i />
                          <i />
                          <i />
                        </div>
                      ) : (
                        <div className="searchCardList">
                          {cardCandidates.map((card, index) => (
                            <motion.button
                              type="button"
                              key={card.code}
                              onClick={() =>
                                moveFromSearch(
                                  `/workspace/cards/${card.code}`,
                                )
                              }
                              initial={{ opacity: 0, y: 9 }}
                              animate={{ opacity: 1, y: 0 }}
                              transition={{ delay: 0.04 + index * 0.045 }}
                            >
                              <CardVisual
                                name={card.name}
                                code={card.code}
                                accent={card.accent}
                                imageUrl={card.image_url}
                                size="small"
                              />
                              <div>
                                <strong>{card.name}</strong>
                                <span>{card.description}</span>
                                <small>
                                  {card.tags.slice(0, 2).join(" · ") ||
                                    (card.card_type === "CREDIT"
                                      ? "신용카드"
                                      : "체크카드")}
                                </small>
                              </div>
                              <ChevronRight size={18} />
                            </motion.button>
                          ))}
                        </div>
                      )}
                    </section>
                  )}

                  {normalizedSearchQuery &&
                    !searchCardsLoading &&
                    cardCandidates.length === 0 &&
                    destinationCandidates.length === 0 && (
                      <section className="searchEmpty">
                        <StarFriend
                          friend="ager"
                          pose={1}
                          motion="curious"
                        />
                        <strong>다른 말로 다시 찾아볼까요?</strong>
                        <span>
                          카드 이름이나 커피·교통 같은 혜택을 입력해 보세요.
                        </span>
                        <button
                          type="button"
                          onClick={() => submitSearch()}
                        >
                          전체 카드에서 검색
                        </button>
                      </section>
                    )}
                </motion.div>
              </AnimatePresence>
            </div>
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
                <button type="button" onClick={() => moveFromMenu("/workspace/cards")}>카드 사용 진단</button>
                <button type="button" onClick={() => moveFromMenu("/workspace/cards?tab=catalog")}>전체 KB카드 둘러보기</button>
              </section>

              <section className="appMenuSection">
                <h2>내 정보</h2>
                <button type="button" onClick={() => moveFromMenu("/login")}>로그인 정보 변경</button>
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

              <div className="appMenuLogout">
                <button type="button" onClick={logoutToHome}>
                  <LogOut size={18} aria-hidden="true" />
                  <span>로그아웃 · 홈으로 이동</span>
                </button>
              </div>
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
                <span className="coachNudgeCtaRow">
                  <strong>Re:Turn과 알아보기</strong>
                  <span className="coachNudgeVisual" aria-hidden="true">
                    <StarFriend
                      friend="bibi"
                      pose={1}
                      motion="care"
                      className="coachNudgeFriend"
                    />
                  </span>
                </span>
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
    </SimulationFrame>
  );
}
