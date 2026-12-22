#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

DATA_DIR="${DATA_DIR:-/data}"
RAG_DIR="${RAG_DIR:-/rag}"
QDRANT_URL="${QDRANT_URL:-http://qdrant:6333}"
QDRANT_COLLECTION="${QDRANT_COLLECTION:-thanglong_hoc_vu}"
EMBED_MODEL="${EMBED_MODEL:-BAAI/bge-m3}"
EMBED_DEVICE="${EMBED_DEVICE:-auto}"
EMBED_BATCH_SIZE="${EMBED_BATCH_SIZE:-16}"
EMBED_MAX_LENGTH="${EMBED_MAX_LENGTH:-1024}"
DENSE_ONLY="${DENSE_ONLY:-false}"
RECREATE_COLLECTION="${RECREATE_COLLECTION:-false}"
INGEST_LIMIT="${INGEST_LIMIT:-0}"
SKIP_CHUNK="${SKIP_CHUNK:-false}"

is_true() {
  case "$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')" in
    1|true|yes|on) return 0 ;;
    *) return 1 ;;
  esac
}

echo "============================================================"
echo "[1/2] Tách chunk RAG học vụ Đại học Thăng Long (0 token AI)"
echo "      DATA_DIR=${DATA_DIR} -> RAG_DIR=${RAG_DIR}"
echo "============================================================"

mkdir -p "${RAG_DIR}"

if is_true "${SKIP_CHUNK}" && [[ -s "${RAG_DIR}/chunks.jsonl" ]]; then
  echo "[INFO] SKIP_CHUNK=true và đã có sẵn ${RAG_DIR}/chunks.jsonl -> bỏ qua bước tách chunk."
else
  if [[ ! -d "${DATA_DIR}/metadata" ]]; then
    echo "[ERROR] Không tìm thấy ${DATA_DIR}/metadata. Hãy đảm bảo đã mount ./metadata:/data/metadata:ro và ./docs:/data/docs:ro." >&2
    exit 1
  fi

  CHUNK_ARGS=(
    --repo-dir "${DATA_DIR}"
    --out-dir "${RAG_DIR}"
    --with-parents
  )
  if [[ "${INGEST_LIMIT}" =~ ^[0-9]+$ ]] && (( INGEST_LIMIT > 0 )); then
    CHUNK_ARGS+=(--limit "${INGEST_LIMIT}")
  fi

  python3 "${APP_DIR}/scripts/build_rag_chunks.py" "${CHUNK_ARGS[@]}"
fi

echo "============================================================"
echo "[2/2] Embedding 100% LOCAL & nạp vào Qdrant Server"
echo "      QDRANT_URL=${QDRANT_URL} | COLLECTION=${QDRANT_COLLECTION}"
echo "      MODEL=${EMBED_MODEL} | DEVICE=${EMBED_DEVICE} | BATCH=${EMBED_BATCH_SIZE}"
echo "============================================================"

EMBED_ARGS=(
  --chunks "${RAG_DIR}/chunks.jsonl"
  --qdrant-url "${QDRANT_URL}"
  --collection "${QDRANT_COLLECTION}"
  --model "${EMBED_MODEL}"
  --device "${EMBED_DEVICE}"
  --batch-size "${EMBED_BATCH_SIZE}"
  --max-length "${EMBED_MAX_LENGTH}"
)

if is_true "${DENSE_ONLY}"; then
  EMBED_ARGS+=(--dense-only)
fi

if is_true "${RECREATE_COLLECTION}"; then
  EMBED_ARGS+=(--recreate)
fi

if [[ "${INGEST_LIMIT}" =~ ^[0-9]+$ ]] && (( INGEST_LIMIT > 0 )); then
  EMBED_ARGS+=(--limit "${INGEST_LIMIT}")
fi

python3 "${APP_DIR}/scripts/embed_rag_local.py" "${EMBED_ARGS[@]}" "$@"

echo "[SUCCESS] Hoàn tất pipeline tách chunk & nạp Qdrant cho kho RAG Đại học Thăng Long!"
