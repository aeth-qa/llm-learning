# Stage 1: build React
FROM node:20-alpine AS web-builder
WORKDIR /app
COPY packages/shared ./packages/shared
COPY apps/web/package*.json ./apps/web/
RUN cd apps/web && npm install
COPY apps/web ./apps/web
RUN cd apps/web && npm run build

# Stage 2: Caddy + статика
FROM caddy:2-alpine
COPY --from=web-builder /app/apps/web/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile