# Frontend Web — Trợ lý Tư vấn Học vụ AI & Cổng Quản trị RAG (ĐH Thăng Long)

Ứng dụng Web Frontend (React 18 + TypeScript + Vite + Tailwind CSS + `react-markdown` / `remark-gfm`) bám sát đặc tả `design/DESIGN_SPEC.md`, `design/tokens.css` và `API_CONTRACT.md`.

## 1. Chạy môi trường phát triển (Local Dev)

```bash
cd frontend
npm install
npm run dev
```

Mặc định Vite chạy tại `http://localhost:5173` và tự động proxy `/api/*`, `/health`, `/stats`, `/search` sang `http://127.0.0.1:8000` (không dính CORS).

## 2. Kiểm tra TypeScript & Build Production

```bash
npx tsc --noEmit
npm run build
```

## 3. Đóng gói Docker & Ghép vào `docker-compose.yml`

```yaml
  rag-web:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    image: thanglong-rag-web:local
    container_name: thanglong-rag-web
    restart: unless-stopped
    depends_on:
      rag-api:
        condition: service_healthy
    ports:
      - "${WEB_PORT:-3000}:80"
```
