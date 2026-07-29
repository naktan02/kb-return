/**
 * 모든 화면에 적용되는 Next.js 루트 레이아웃이다.
 * 전역 스타일, 검색·공유 메타데이터, 모바일 뷰포트 정책만 선언하고
 * 사용자 세션이나 화면별 데이터는 하위 페이지가 책임진다.
 */
import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "KB Re:Turn | 지난 결제의 아쉬움을, 다음 혜택으로",
    template: "%s | KB Re:Turn",
  },
  description:
    "지난 결제의 혜택을 확인하고 다음에 쓸 KB국민카드를 안내하는 AI 혜택 코치",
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
