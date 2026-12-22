#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

QDRANT_HTTP_PORT="${QDRANT_HTTP_PORT:-6333}"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3000}"
QDRANT_COLLECTION="${QDRANT_COLLECTION:-thanglong_hoc_vu}"

usage() {
  cat <<EOF
Cách dùng: ./scripts/run_docker_rag.sh <lệnh> [tham số]

Các lệnh hỗ trợ:
  qdrant    Chỉ khởi động Qdrant Vector DB (cổng ${QDRANT_HTTP_PORT})
  ingest    Khởi động Qdrant + tách chunk DOCX + chạy embedding 100% local nạp vào Qdrant
  up        Khởi động Qdrant + FastAPI RAG API (cổng ${API_PORT}) + Web Frontend (cổng ${WEB_PORT})
  full      Chạy trọn gói 1 lệnh: qdrant -> ingest -> up
  down      Dừng các container (vẫn giữ nguyên dữ liệu trong Docker volumes)
  status    Kiểm tra trạng thái container, Qdrant health & số lượng vector đã nạp
  logs      Xem log trực tiếp (mặc định tất cả service, hoặc truyền tên service: qdrant / rag-api)
EOF
}

wait_for_qdrant() {
  echo "[INFO] Đang chờ Qdrant sẵn sàng tại http://localhost:${QDRANT_HTTP_PORT}/readyz ..."
  for _ in {1..30}; do
    if curl -fsS "http://localhost:${QDRANT_HTTP_PORT}/readyz" >/dev/null 2>&1; then
      echo "[OK] Qdrant đã sẵn sàng! Dashboard: http://localhost:${QDRANT_HTTP_PORT}/dashboard"
      return 0
    fi
    sleep 1
  done
  echo "[WARN] Qdrant chưa phản hồi sau 30 giây. Kiểm tra bằng: ./scripts/run_docker_rag.sh logs qdrant" >&2
  return 1
}

cmd="${1:-help}"
shift || true

case "${cmd}" in
  qdrant)
    docker compose up -d qdrant
    wait_for_qdrant
    ;;

  ingest)
    docker compose up -d qdrant
    wait_for_qdrant
    docker compose --profile ingest run --rm --build rag-indexer "$@"
    ;;

  up)
    docker compose up -d --build qdrant rag-api rag-web "$@"
    wait_for_qdrant
    echo "[OK] Hệ thống Web RAG đang sẵn sàng:"
    echo "     - Giao diện Web: http://localhost:${WEB_PORT}"
    echo "     - RAG API      : http://localhost:${API_PORT}"
    echo "     - Healthcheck  : http://localhost:${API_PORT}/health"
    echo "     - Swagger Docs : http://localhost:${API_PORT}/docs"
    ;;

  full)
    docker compose up -d qdrant
    wait_for_qdrant
    docker compose --profile ingest run --rm --build rag-indexer
    docker compose up -d --build rag-api rag-web
    echo "[OK] Hệ thống RAG + Qdrant + Web Frontend đã sẵn sàng tại http://localhost:${WEB_PORT}"
    ;;

  down)
    docker compose --profile ingest down "$@"
    ;;

  status)
    echo "=== Docker Containers ==="
    docker compose --profile ingest ps
    echo ""
    echo "=== Qdrant Readyz (http://localhost:${QDRANT_HTTP_PORT}/readyz) ==="
    curl -fsS "http://localhost:${QDRANT_HTTP_PORT}/readyz" 2>/dev/null && echo "" || echo "Qdrant chưa chạy."
    echo ""
    echo "=== Qdrant Collection (${QDRANT_COLLECTION}) ==="
    curl -fsS "http://localhost:${QDRANT_HTTP_PORT}/collections/${QDRANT_COLLECTION}" 2>/dev/null && echo "" || echo "Collection ${QDRANT_COLLECTION} chưa được tạo."
    echo ""
    echo "=== FastAPI RAG Health (http://localhost:${API_PORT}/health) ==="
    curl -fsS "http://localhost:${API_PORT}/health" 2>/dev/null && echo "" || echo "rag-api chưa chạy."
    ;;

  logs)
    docker compose --profile ingest logs -f "$@"
    ;;

  help|-h|--help)
    usage
    ;;

  *)
    echo "[ERROR] Lệnh không hợp lệ: ${cmd}" >&2
    usage
    exit 1
    ;;
esac
