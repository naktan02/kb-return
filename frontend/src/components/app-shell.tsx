"use client";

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
      cancelled = true;
    };
  }, []);

  if (!ready) {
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
