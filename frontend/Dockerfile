# 의존성 잠금파일만 먼저 복사해 소스 변경 시 npm ci 계층을 재사용한다.
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:24-alpine AS builder
WORKDIR /app
# 브라우저에 공개 가능한 NAVER Client ID만 빌드 인자로 받는다. Secret은 금지한다.
ARG NEXT_PUBLIC_NAVER_MAPS_CLIENT_ID=""
ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_OPTIONS=--max-old-space-size=768
ENV NEXT_PUBLIC_NAVER_MAPS_CLIENT_ID=${NEXT_PUBLIC_NAVER_MAPS_CLIENT_ID}
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:24-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
# standalone 결과와 정적 자산만 비루트 런타임으로 옮겨 빌드 도구를 제외한다.
RUN addgroup --system --gid 10001 kbreturn \
    && adduser --system --uid 10001 --ingroup kbreturn kbreturn
COPY --from=builder --chown=kbreturn:kbreturn /app/public ./public
COPY --from=builder --chown=kbreturn:kbreturn /app/.next/standalone ./
COPY --from=builder --chown=kbreturn:kbreturn /app/.next/static ./.next/static
USER kbreturn
EXPOSE 3000
CMD ["node", "server.js"]
