# Multi-stage build for the OCMS single-page application.
#
# Build context is ../frontend (see deploy/docker-compose.yml).
#
#   docker build -f deploy/frontend.Dockerfile -t ocms-frontend:latest frontend
#
# nginx.conf, nginx.http.conf and the TLS material are bind-mounted by compose
# rather than baked in, so an operator can change them without a rebuild.
#
FROM node:22-alpine AS build

WORKDIR /app

# Install from the lockfile only, so the image matches what was tested.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime

# The stock entrypoint stays in place: it forwards SIGTERM to nginx so
# `docker compose stop` drains connections instead of killing them.
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80 443
