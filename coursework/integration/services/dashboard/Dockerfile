# ---------- Stage 1: build React/Vite dashboard ----------
FROM node:22-alpine AS build

WORKDIR /app

COPY services/dashboard/frontend/package*.json ./
RUN npm ci --no-audit --no-fund

COPY services/dashboard/frontend/ ./
RUN npm run build

# ---------- Stage 2: serve static files + reverse proxy to predictor ----------
FROM nginx:1.27-alpine

COPY services/dashboard/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
