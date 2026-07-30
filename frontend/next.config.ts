/**
 * Next.js 빌드·프록시·보안 헤더 설정.
 * 브라우저는 같은 출처의 /api만 호출하고 환경별 실제 API 주소는 rewrite가 흡수한다.
 */
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  productionBrowserSourceMaps: false,
  experimental: {
    // 제한된 배포 VM에서 빌드 프로세스가 과도하게 병렬화되지 않게 한다.
    cpus: 1,
    optimizePackageImports: ["lucide-react", "motion"],
  },
  async rewrites() {
    // 로컬 next dev는 Docker gateway를 API 단일 진입점으로 사용한다. 운영
    // 컨테이너에서는 Nginx가 /api를 직접 중계하므로 별도 대상이 필요 없다.
    // 필요하면 API_PROXY_TARGET으로 개발 대상만 명시적으로 바꿀 수 있다.
    const target =
      process.env.API_PROXY_TARGET ??
      (process.env.NODE_ENV === "development"
        ? "http://127.0.0.1:18080"
        : undefined);
    if (!target) return [];
    return [
      {
        source: "/api/:path*",
        destination: `${target}/api/:path*`,
      },
      {
        source: "/health/:path*",
        destination: `${target}/health/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=(self)",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
