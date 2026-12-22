#!/usr/bin/env python3
"""
FastAPI RAG Backend hoàn chỉnh cho kho dữ liệu học vụ Đại học Thăng Long:
- Giữ nguyên `/health`, `/stats`, `/search` (Embedding BAAI/bge-m3 100% local + Qdrant Hybrid RRF)
- Bổ sung Auth JWT (`/api/auth/*`), Quản lý hội thoại & Chat RAG (`/api/conversations*`, `/api/chat`),
  Quản trị Admin (`/api/admin/*`) và Google Cloud Vertex AI (kèm Mock Fallback khi chưa có key).
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.auth import seed_admin_user
from app.database import DATABASE_URL, IS_SQLITE, SessionLocal, get_database_engine_name, init_db
from app.rag_engine import (
    DENSE_ONLY_DEFAULT,
    EMBED_DEVICE,
    EMBED_MODEL,
    EMBED_PROVIDER,
    PARENTS_PATH,
    PRELOAD_MODEL,
    QDRANT_COLLECTION,
    QDRANT_PATH,
    QDRANT_URL,
    RESOLVED_EMBED_PROVIDER,
    SearchRequest,
    collection_has_sparse,
    detect_device,
    execute_rag_search,
    state,
)
from app.routers.admin_router import router as admin_router
from app.routers.auth_router import router as auth_router
from app.routers.chat_router import get_chat_history_limit, router as chat_router
from app.vertex_client import vertex_client


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").strip()
    if not raw:
        return ["http://localhost:3000", "http://localhost:5173"]
    if raw == "*":
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_admin_user(db)
    if PRELOAD_MODEL:
        state.get_embedder()
    yield
    state.close()


app = FastAPI(
    title="Thang Long University RAG & Academic Assistant API",
    description=(
        "Backend tư vấn học vụ Trường Đại học Thăng Long: embedding BAAI/bge-m3 local hoặc Google Vertex AI + Qdrant, "
        "Auth JWT, Quản lý hội thoại SQLite/MySQL/Postgres, Quản trị Admin và Google Cloud Vertex AI."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

_cors_origins = _parse_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=_cors_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(admin_router)


@app.get("/health")
def health_check() -> dict[str, Any]:
    qdrant_ok = False
    qdrant_error: str | None = None
    collection_exists = False
    points_count = 0

    try:
        client = state.get_client()
        collections_resp = client.get_collections()
        qdrant_ok = True
        names = {c.name for c in collections_resp.collections}
        collection_exists = QDRANT_COLLECTION in names
        if collection_exists:
            c_info = client.get_collection(QDRANT_COLLECTION)
            points_count = int(c_info.points_count or 0)
    except Exception as exc:
        qdrant_error = str(exc)

    emb = state.embedder
    model_status = {
        "model_name": EMBED_MODEL,
        "provider": EMBED_PROVIDER,
        "resolved_provider": RESOLVED_EMBED_PROVIDER,
        "requested_device": EMBED_DEVICE,
        "resolved_device": emb.device if emb else (
            "vertex" if RESOLVED_EMBED_PROVIDER == "vertex" else detect_device(EMBED_DEVICE)
        ),
        "loaded": emb is not None,
        "backend": emb.backend if emb else None,
        "dense_dim": emb.dense_dim if emb else None,
        "supports_sparse": emb.supports_sparse if emb else (
            False if RESOLVED_EMBED_PROVIDER == "vertex" else not DENSE_ONLY_DEFAULT
        ),
        "dense_only_default": DENSE_ONLY_DEFAULT,
        "error": state.embedder_error,
    }

    if not qdrant_ok:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "qdrant_connected": False,
                "qdrant_url": QDRANT_URL or QDRANT_PATH,
                "qdrant_error": qdrant_error,
                "collection": QDRANT_COLLECTION,
                "model": model_status,
            },
        )

    return {
        "status": "ok",
        "qdrant_connected": True,
        "qdrant_url": QDRANT_URL or QDRANT_PATH,
        "collection": QDRANT_COLLECTION,
        "collection_exists": collection_exists,
        "points_count": points_count,
        "parents_file": str(PARENTS_PATH),
        "parents_available": PARENTS_PATH.exists(),
        "chat_history_limit": get_chat_history_limit(),
        "model": model_status,
        "database": {
            "engine": get_database_engine_name(),
            "wal_mode": IS_SQLITE,
            "configured": bool(DATABASE_URL),
        },
        "vertex_ai": vertex_client.get_status(),
    }


@app.get("/stats")
def collection_stats() -> dict[str, Any]:
    try:
        client = state.get_client()
        exists = client.collection_exists(QDRANT_COLLECTION)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Không kết nối được Qdrant: {exc}") from exc

    parents_map = state.get_parents_map()
    if not exists:
        return {
            "collection": QDRANT_COLLECTION,
            "exists": False,
            "status": "not_created",
            "points_count": 0,
            "parents_count": len(parents_map),
            "config": None,
        }

    info = client.get_collection(QDRANT_COLLECTION)
    info_dict = info.model_dump() if hasattr(info, "model_dump") else info.dict()

    return {
        "collection": QDRANT_COLLECTION,
        "exists": True,
        "status": str(info.status),
        "points_count": int(info.points_count or 0),
        "indexed_vectors_count": int(getattr(info, "indexed_vectors_count", 0) or 0),
        "segments_count": int(getattr(info, "segments_count", 0) or 0),
        "has_sparse_index": collection_has_sparse(info),
        "parents_count": len(parents_map),
        "config": info_dict.get("config"),
        "payload_schema": info_dict.get("payload_schema"),
    }


@app.post("/search")
def search_rag(req: SearchRequest) -> dict[str, Any]:
    return execute_rag_search(req)
