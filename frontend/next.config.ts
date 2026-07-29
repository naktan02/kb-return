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
    // API_PROXY_TARGET이 없는 환경에서는 Next.js 자체 라우트만 사용한다.
    const target = process.env.API_PROXY_TARGET;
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
