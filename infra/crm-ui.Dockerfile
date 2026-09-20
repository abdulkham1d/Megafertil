# Consultant CRM UI (crm-ui/): Vite build, served by nginx which also proxies /api to
# the CRM container so the browser sees one origin. Build context is the repo root:
#   docker build -f infra/crm-ui.Dockerfile .
FROM node:22-alpine AS build
WORKDIR /app
COPY crm-ui/package.json crm-ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY crm-ui/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY infra/crm-ui.nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
