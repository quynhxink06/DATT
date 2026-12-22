# Stage 1: Build React + TypeScript + Vite static bundle (Debian slim/glibc avoids Alpine musl DNS bugs)
FROM node:20-slim AS builder

WORKDIR /app

COPY package.json ./
RUN NODE_OPTIONS="--dns-result-order=ipv4first" yarn install --non-interactive --network-concurrency 2 --network-timeout 120000

COPY . .

ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN yarn build

# Stage 2: Serve SPA & Reverse Proxy /api/* to rag-api:8000 via Nginx
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
