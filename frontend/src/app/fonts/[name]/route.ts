/**
 * Git에 포함할 수 없는 KB 전용 WOFF를 운영 런타임 마운트에서만 읽어 제공한다.
 * 요청 파일명을 허용 목록으로 제한해 경로 이동 공격을 막고, 폰트가 없어도
 * 시스템 글꼴로 정상 표시되도록 404를 반환한다.
 */
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { NextResponse } from "next/server";

const allowedFonts = new Set([
  "KBFGText-Light.woff",
  "KBFGText-Medium.woff",
]);

export async function GET(
  _: Request,
  context: { params: Promise<{ name: string }> },
) {
  const { name } = await context.params;
  // resolve보다 먼저 파일명을 제한해야 ../를 이용한 마운트 밖 파일 조회를 막을 수 있다.
  if (!allowedFonts.has(name)) {
    return new NextResponse("Not found", { status: 404 });
  }

  const configuredDirectory = process.env.KB_FONT_DIR;
  if (!configuredDirectory) {
    return new NextResponse("Runtime font not mounted", { status: 404 });
  }

  try {
    // Turbopack이 빌드 시점 파일 의존성으로 묶지 않게 하고, 실행 중 마운트된
    // 디렉터리에서만 읽는다. 따라서 WOFF 원본은 이미지나 JS 번들에 포함되지 않는다.
    const bytes = await readFile(
      resolve(
        /* turbopackIgnore: true */ process.cwd(),
        configuredDirectory,
        name,
      ),
    );
    return new NextResponse(bytes, {
      headers: {
        "Content-Type": "font/woff",
        "Cache-Control": "private, max-age=86400",
        "X-Robots-Tag": "noindex, nofollow",
      },
    });
  } catch {
    return new NextResponse("Runtime font not mounted", { status: 404 });
  }
}
