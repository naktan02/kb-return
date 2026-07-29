FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:24-alpine AS builder
WORKDIR /app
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
RUN addgroup --system --gid 10001 kbreturn \
    && adduser --system --uid 10001 --ingroup kbreturn kbreturn
COPY --from=builder --chown=kbreturn:kbreturn /app/public ./public
COPY --from=builder --chown=kbreturn:kbreturn /app/.next/standalone ./
COPY --from=builder --chown=kbreturn:kbreturn /app/.next/static ./.next/static
USER kbreturn
EXPOSE 3000
CMD ["node", "server.js"]
