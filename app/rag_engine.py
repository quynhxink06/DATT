"""
Lõi truy xuất Qdrant với embedding BAAI/bge-m3 local hoặc Google Vertex AI.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient, models

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.vertex_client import load_project_env  # noqa: E402

load_project_env(ROOT_DIR)

from embed_rag_local import (  # noqa: E402
    DEFAULT_COLLECTION,
    DEFAULT_MODEL,
    DEFAULT_VERTEX_EMBED_MODEL,
    create_embedder,
    detect_device,
    resolve_embed_provider,
)


def env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333").strip()
QDRANT_PATH = os.getenv("QDRANT_PATH", "rag/qdrant_db").strip()
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION).strip() or DEFAULT_COLLECTION
EMBED_PROVIDER = os.getenv("EMBED_PROVIDER", "auto").strip() or "auto"
_configured_model = os.getenv("EMBED_MODEL", "").strip()
EMBED_MODEL = _configured_model or (DEFAULT_VERTEX_EMBED_MODEL if EMBED_PROVIDER == "vertex" else DEFAULT_MODEL)
RESOLVED_EMBED_PROVIDER = resolve_embed_provider(EMBED_PROVIDER, EMBED_MODEL)
EMBED_DEVICE = os.getenv("EMBED_DEVICE", "auto").strip() or "auto"
EMBED_MAX_LENGTH = int(os.getenv("EMBED_MAX_LENGTH", "1024"))
EMBED_OUTPUT_DIM = max(0, int(os.getenv("EMBED_OUTPUT_DIM", "0") or "0"))
VERTEX_EMBED_CONCURRENCY = max(1, int(os.getenv("VERTEX_EMBED_CONCURRENCY", "8")))
DENSE_ONLY_DEFAULT = env_bool("DENSE_ONLY", False)
PRELOAD_MODEL = env_bool("PRELOAD_MODEL", False)

_DEFAULT_PARENTS = "/rag/parents.jsonl" if Path("/rag/parents.jsonl").exists() else "rag/parents.jsonl"
PARENTS_PATH = Path(os.getenv("PARENTS_PATH", _DEFAULT_PARENTS))


class AppState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.client: QdrantClient | None = None
        self.embedder: Any = None
        self.embedder_error: str | None = None
        self.parents_cache: dict[str, dict[str, Any]] = {}
        self.parents_mtime: float = -1.0

    def get_client(self) -> QdrantClient:
        if self.client is None:
            with self.lock:
                if self.client is None:
                    if QDRANT_URL:
                        self.client = QdrantClient(url=QDRANT_URL, timeout=15)
                    else:
                        qpath = Path(QDRANT_PATH).resolve()
                        qpath.mkdir(parents=True, exist_ok=True)
                        self.client = QdrantClient(path=str(qpath))
        return self.client

    def get_embedder(self) -> Any:
        if self.embedder is None:
            with self.lock:
                if self.embedder is None:
                    try:
                        resolved_device = detect_device(EMBED_DEVICE) if RESOLVED_EMBED_PROVIDER == "local" else "vertex"
                        self.embedder = create_embedder(
                            provider=RESOLVED_EMBED_PROVIDER,
                            model_name=EMBED_MODEL,
                            device=resolved_device,
                            use_sparse=not DENSE_ONLY_DEFAULT,
                            max_length=EMBED_MAX_LENGTH,
                            output_dim=EMBED_OUTPUT_DIM,
                            concurrency=VERTEX_EMBED_CONCURRENCY,
                        )
                        self.embedder_error = None
                    except Exception as exc:
                        self.embedder_error = str(exc)
                        raise
        return self.embedder

    def get_parents_map(self) -> dict[str, dict[str, Any]]:
        if not PARENTS_PATH.exists():
            return {}
        try:
            mtime = PARENTS_PATH.stat().st_mtime
        except OSError:
            return self.parents_cache

        if mtime != self.parents_mtime:
            with self.lock:
                if mtime != self.parents_mtime:
                    mapping: dict[str, dict[str, Any]] = {}
                    with PARENTS_PATH.open("r", encoding="utf-8") as f:
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            obj = json.loads(line)
                            pid = obj.get("parent_id")
                            if pid:
                                mapping[pid] = obj
                    self.parents_cache = mapping
                    self.parents_mtime = mtime
        return self.parents_cache

    def close(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None


state = AppState()


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Câu hỏi học vụ cần tra cứu")
    top_k: int = Field(default=5, ge=1, le=50, description="Số lượng kết quả trả về (1..50)")
    topic_slug: str | None = Field(default=None, description="Lọc theo chủ đề (vd: hoc-phi, hoc-bong, tot-nghiep)")
    year: int | None = Field(default=None, description="Lọc chính xác theo năm văn bản (vd: 2026)")
    min_year: int | None = Field(default=None, description="Lọc văn bản từ năm này trở đi (vd: 2024)")
    academic_year: str | None = Field(default=None, description="Lọc theo năm học (vd: 2025-2026)")
    cohort: str | None = Field(default=None, description="Lọc theo khóa/hệ (vd: K38, dai_hoc_chinh_quy)")
    chunk_type: str | None = Field(default=None, description="Lọc theo loại chunk (full_notice | section | table)")
    dense_only: bool = Field(default=False, description="Chỉ tìm bằng Dense vector (bỏ qua Sparse RRF)")
    include_parent: bool = Field(default=True, description="Đính kèm văn bản mục cha (parent_text) nếu có parents.jsonl")


def collection_has_sparse(info: Any) -> bool:
    try:
        sparse_cfg = getattr(info.config.params, "sparse_vectors", None)
        if isinstance(sparse_cfg, dict):
            return "sparse" in sparse_cfg
    except Exception:
        pass
    return False


def get_qdrant_summary() -> dict[str, Any]:
    try:
        client = state.get_client()
        collections_resp = client.get_collections()
        names = {c.name for c in collections_resp.collections}
        exists = QDRANT_COLLECTION in names
        points_count = 0
        col_status = "not_created"
        if exists:
            c_info = client.get_collection(QDRANT_COLLECTION)
            points_count = int(c_info.points_count or 0)
            col_status = str(c_info.status)
        return {
            "connected": True,
            "collection": QDRANT_COLLECTION,
            "collection_exists": exists,
            "points_count": points_count,
            "status": col_status,
            "error": None,
        }
    except Exception as exc:
        return {
            "connected": False,
            "collection": QDRANT_COLLECTION,
            "collection_exists": False,
            "points_count": 0,
            "status": "unreachable",
            "error": str(exc),
        }


def execute_rag_search(req: SearchRequest) -> dict[str, Any]:
    t0 = time.perf_counter()
    query_text = req.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Trường `query` không được để trống.")

    try:
        client = state.get_client()
        if not client.collection_exists(QDRANT_COLLECTION):
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Collection `{QDRANT_COLLECTION}` chưa tồn tại trên Qdrant. "
                    "Hãy chạy `./scripts/run_docker_rag.sh ingest` để nạp dữ liệu trước."
                ),
            )
        col_info = client.get_collection(QDRANT_COLLECTION)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Lỗi kết nối Qdrant: {exc}") from exc

    if int(col_info.points_count or 0) == 0:
        return {
            "query": query_text,
            "collection": QDRANT_COLLECTION,
            "search_mode": "empty_collection",
            "total": 0,
            "took_ms": round((time.perf_counter() - t0) * 1000, 2),
            "results": [],
        }

    try:
        embedder = state.get_embedder()
        dense_vecs, sparse_vecs = embedder.encode_batch(
            [query_text], batch_size=1, task_type="RETRIEVAL_QUERY"
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Lỗi chạy embedding provider `{RESOLVED_EMBED_PROVIDER}` với model `{EMBED_MODEL}`: {exc}",
        ) from exc

    q_dense = dense_vecs[0]
    q_sparse = sparse_vecs[0] if sparse_vecs else None

    must_conditions: list[Any] = []
    if req.topic_slug:
        must_conditions.append(
            models.FieldCondition(key="topic_slug", match=models.MatchValue(value=req.topic_slug.strip()))
        )
    if req.year is not None:
        # Lưu ý: payload `year` trong Qdrant có thể là int hoặc str số ("2026"), nhưng schema hiện tại là integer
        must_conditions.append(
            models.FieldCondition(key="year", match=models.MatchValue(value=req.year))
        )
    if req.min_year is not None:
        must_conditions.append(
            models.FieldCondition(key="year", range=models.Range(gte=req.min_year))
        )
    if req.academic_year:
        must_conditions.append(
            models.FieldCondition(key="academic_year", match=models.MatchValue(value=req.academic_year.strip()))
        )
    if req.cohort:
        must_conditions.append(
            models.FieldCondition(key="cohorts", match=models.MatchValue(value=req.cohort.strip()))
        )
    if req.chunk_type:
        must_conditions.append(
            models.FieldCondition(key="chunk_type", match=models.MatchValue(value=req.chunk_type.strip()))
        )

    q_filter = models.Filter(must=must_conditions) if must_conditions else None

    use_hybrid = (
        bool(q_sparse)
        and not req.dense_only
        and not DENSE_ONLY_DEFAULT
        and collection_has_sparse(col_info)
    )

    prefetch_limit = max(20, req.top_k * 4)
    if use_hybrid and q_sparse is not None:
        search_mode = "hybrid_rrf"
        res = client.query_points(
            collection_name=QDRANT_COLLECTION,
            prefetch=[
                models.Prefetch(
                    query=q_dense,
                    using="dense",
                    filter=q_filter,
                    limit=prefetch_limit,
                ),
                models.Prefetch(
                    query=models.SparseVector(
                        indices=list(q_sparse.keys()),
                        values=list(q_sparse.values()),
                    ),
                    using="sparse",
                    filter=q_filter,
                    limit=prefetch_limit,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=req.top_k,
            with_payload=True,
        )
    else:
        search_mode = "dense"
        res = client.query_points(
            collection_name=QDRANT_COLLECTION,
            query=q_dense,
            using="dense",
            query_filter=q_filter,
            limit=req.top_k,
            with_payload=True,
        )

    parents_map = state.get_parents_map() if req.include_parent else {}
    items: list[dict[str, Any]] = []
    for rank, pt in enumerate(res.points, start=1):
        payload = dict(pt.payload or {})
        parent_id = payload.get("parent_id") or ""
        parent_obj = parents_map.get(parent_id) if (req.include_parent and parent_id) else None
        parent_text = parent_obj.get("text") if parent_obj else None

        items.append(
            {
                "rank": rank,
                "score": float(pt.score),
                "point_id": str(pt.id),
                "chunk_id": payload.get("chunk_id", ""),
                "doc_id": payload.get("doc_id", ""),
                "parent_id": parent_id,
                "chunk_type": payload.get("chunk_type", ""),
                "heading_path": payload.get("heading_path", ""),
                "text": payload.get("text", ""),
                "parent_text": parent_text,
                "citation": {
                    "source_title": payload.get("source_title", ""),
                    "target_title": payload.get("target_title", ""),
                    "source_page_url": payload.get("source_page_url", ""),
                    "target_url": payload.get("target_url", ""),
                    "docx_path": payload.get("docx_path", ""),
                    "source_pages": payload.get("source_pages", []),
                },
                "payload": payload,
            }
        )

    return {
        "query": query_text,
        "collection": QDRANT_COLLECTION,
        "search_mode": search_mode,
        "total": len(items),
        "took_ms": round((time.perf_counter() - t0) * 1000, 2),
        "results": items,
    }
