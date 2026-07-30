/**
 * 모든 화면에 적용되는 Next.js 루트 레이아웃이다.
 * 전역 스타일, 검색·공유 메타데이터, 모바일 뷰포트 정책만 선언하고
 * 사용자 세션이나 화면별 데이터는 하위 페이지가 책임진다.
 */
import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "KB Re:Turn 프로토타입 시연",
    template: "%s | KB Re:Turn",
  },
  description:
    "고객의 잃어버린 혜택을 되찾고 흩어진 결제액을 KB 생태계로 연결하는 초개인화 혜택 서비스",
  applicationName: "KB Re:Turn",
  manifest: "/manifest.webmanifest",
  robots: { index: false, follow: false },
  icons: {
    icon: [{ url: "/favicon.ico", type: "image/x-icon" }],
    shortcut: ["/favicon.ico"],
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  viewportFit: "cover",
  themeColor: "#ffbc00",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  );
}
