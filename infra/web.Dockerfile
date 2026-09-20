# MegaFertil public website (web/): Vike build, served by the Hono server in
# dist/server/index.mjs which also proxies /api/public and /media to the CRM.
# Build context is the repo root:  docker build -f infra/web.Dockerfile .
FROM node:22-alpine AS build
WORKDIR /app
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production PORT=3000
COPY web/package.json web/package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY --from=build /app/dist ./dist
RUN addgroup -S app && adduser -S app -G app && chown -R app:app /app
USER app
EXPOSE 3000
CMD ["node", "dist/server/index.mjs"]
