/**
 * 모든 화면에 적용되는 Next.js 루트 레이아웃이다.
 * 전역 스타일, 검색·공유 메타데이터, 모바일 뷰포트 정책만 선언하고
 * 사용자 세션이나 화면별 데이터는 하위 페이지가 책임진다.
 */
import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "KB Re:Turn | 놓친 혜택을 확인하다",
    template: "%s | KB Re:Turn",
  },
  description:
    "지난 결제에서 놓친 KB국민카드 혜택을 확인하고 다음 결제를 안내하는 금융습관 코치",
  applicationName: "KB Re:Turn",
  manifest: "/manifest.webmanifest",
  robots: { index: false, follow: false },
  icons: [{ rel: "icon", url: "/brand/kb-symbol.jpg" }],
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
