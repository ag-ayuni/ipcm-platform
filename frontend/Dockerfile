# ---- Stage 1: build the React app ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Leave VITE_API_URL empty to call the API through the nginx /api proxy (same origin)
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# ---- Stage 2: serve with nginx (unprivileged) on FRONTEND_PORT ----
FROM nginxinc/nginx-unprivileged:1.28-alpine
# Port the web server listens on. Set FRONTEND_PORT in .env (Compose passes it here as a build arg and at run time).
# Use a port of 1024 or above: the container runs as a non-root user.
ARG FRONTEND_PORT=8080
ENV FRONTEND_PORT=${FRONTEND_PORT} \
    API_UPSTREAM=http://backend:8000 \
    ADMIN_PATH=admin
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE ${FRONTEND_PORT}
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- "http://127.0.0.1:${FRONTEND_PORT}/healthz" || exit 1
