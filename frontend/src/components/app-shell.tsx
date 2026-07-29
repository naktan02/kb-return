"use client";

/**
 * 로그인 이후 모든 업무 화면이 공유하는 모바일 앱 골격이다.
 * 상단 제목과 하단 5개 탐색의 위치를 고정하고, 현재 경로에 맞는 활성 상태와
 * 안전영역 패딩을 한 곳에서 관리해 페이지마다 하단바가 뜨는 현상을 막는다.
 */
import {
  Bot,
  ChevronLeft,
  Compass,
  Home,
  MapPinned,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getToken, startDemo } from "@/lib/api";
import { KBBrand } from "./brand";
import { LoadingState } from "./loading";

const nav = [
  { href: "/workspace/return", label: "리턴", icon: Home },
  { href: "/workspace/replays", label: "리플레이", icon: RotateCcw },
  { href: "/workspace/navigator", label: "내비게이터", icon: Compass },
  { href: "/workspace/map", label: "지도", icon: MapPinned },
  { href: "/workspace/coach", label: "코치", icon: Bot },
];

export function AppShell({
  children,
  title,
  back,
  action,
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

  useEffect(() => {
    let cancelled = false;
    async function ensureSession() {
      try {
        // workspace URL로 바로 들어온 새 탭도 별도 인증 폼 없이 열리도록 저장된
        // 토큰이 없을 때만 기본 합성 세션을 만든다.
        if (!getToken()) await startDemo();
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
          <LoadingState label="안전하게 서비스에 연결하고 있어요" />
        )}
      </main>
    );
  }

  return (
    <div className="appCanvas">
      <header className="appHeader">
        <div className="appHeaderInner">
          {back ? (
            <button
              className="iconButton"
              type="button"
              onClick={() => router.back()}
              aria-label="이전 화면"
            >
              <ChevronLeft />
            </button>
          ) : (
            <KBBrand />
          )}
          {title && <strong className="appHeaderTitle">{title}</strong>}
          <div className="appHeaderAction">
            {action || <Sparkles size={20} aria-hidden="true" />}
          </div>
        </div>
      </header>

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

      <nav className="bottomNav" aria-label="주요 메뉴">
        {nav.map((item) => {
          const Icon = item.icon;
          const active =
            pathname === item.href ||
            (item.href === "/workspace/replays" && pathname.startsWith("/workspace/replay/"));
          return (
            <button
              type="button"
              className={active ? "active" : ""}
              key={item.href}
              onClick={() => router.push(item.href)}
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
