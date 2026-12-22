#!/usr/bin/env python3
"""
Truy vấn thử nghiệm trên Qdrant bằng embedding local hoặc Google Vertex AI
(Hybrid Dense + Sparse RRF khi dùng BGE-M3)
với bộ lọc học vụ (`topic_slug`, `year`, `academic_year`, `cohort`) và trích dẫn nguồn gốc.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from embed_rag_local import (
    DEFAULT_COLLECTION,
    DEFAULT_MODEL,
    DEFAULT_VERTEX_EMBED_MODEL,
    create_embedder,
    detect_device,
    load_project_env,
    resolve_embed_provider,
)


def load_parents_map(parents_path: Path) -> dict[str, dict[str, Any]]:
    if not parents_path.exists():
        return {}
    mapping: dict[str, dict[str, Any]] = {}
    with parents_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            mapping[obj["parent_id"]] = obj
    return mapping


def main() -> int:
    load_project_env(Path(__file__).resolve().parent.parent)
    parser = argparse.ArgumentParser(description="Truy vấn thử nghiệm kho RAG Thăng Long bằng local hoặc Vertex AI.")
    parser.add_argument("query", help="Câu hỏi học vụ cần tra cứu")
    parser.add_argument("--qdrant-path", default="rag/qdrant_db", help="Thư mục Qdrant local")
    parser.add_argument("--qdrant-url", default=os.getenv("QDRANT_URL", ""), help="URL Qdrant server (nếu dùng server)")
    parser.add_argument("--collection", default=os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION), help="Tên collection")
    parser.add_argument("--parents", default="rag/parents.jsonl", help="Đường dẫn parents.jsonl (tùy chọn)")
    parser.add_argument("--provider", choices=["auto", "local", "vertex"], default=os.getenv("EMBED_PROVIDER", "auto"))
    parser.add_argument("--model", default=os.getenv("EMBED_MODEL", ""), help="Model embedding (phải trùng model đã index)")
    parser.add_argument("--output-dim", type=int, default=int(os.getenv("EMBED_OUTPUT_DIM", "0") or "0"))
    parser.add_argument("--concurrency", type=int, default=max(1, int(os.getenv("VERTEX_EMBED_CONCURRENCY", "8"))))
    parser.add_argument("--batch-size", type=int, default=max(1, int(os.getenv("EMBED_BATCH_SIZE", "16"))))
    parser.add_argument("--device", default="auto", choices=["auto", "cuda", "mps", "cpu"])
    parser.add_argument("--top-k", type=int, default=5, help="Số kết quả trả về")
    parser.add_argument("--topic", default="", help="Lọc theo topic_slug (vd: hoc-phi, hoc-bong, tot-nghiep)")
    parser.add_argument("--year", type=int, default=0, help="Lọc theo năm (vd: 2026)")
    parser.add_argument("--academic-year", default="", help="Lọc theo năm học (vd: 2026-2027)")
    parser.add_argument("--cohort", default="", help="Lọc theo khóa/hệ (vd: K38, thac_si, dai_hoc_chinh_quy)")
    parser.add_argument("--dense-only", action="store_true", help="Chỉ tìm kiếm bằng Dense vector")
    args = parser.parse_args()
    model_name = args.model.strip()
    if not model_name:
        model_name = DEFAULT_VERTEX_EMBED_MODEL if args.provider == "vertex" else DEFAULT_MODEL
    resolved_provider = resolve_embed_provider(args.provider, model_name)

    from qdrant_client import QdrantClient, models

    device = detect_device(args.device) if resolved_provider == "local" else "vertex"
    embedder = create_embedder(
        provider=resolved_provider,
        model_name=model_name,
        device=device,
        use_sparse=not args.dense_only,
        max_length=1024,
        output_dim=args.output_dim,
        concurrency=args.concurrency,
    )
    dense_vecs, sparse_vecs = embedder.encode_batch(
        [args.query], batch_size=1, task_type="RETRIEVAL_QUERY"
    )
    q_dense = dense_vecs[0]
    q_sparse = sparse_vecs[0] if sparse_vecs else None

    client = QdrantClient(url=args.qdrant_url) if args.qdrant_url else QdrantClient(path=str(Path(args.qdrant_path).resolve()))

    must_conditions = []
    if args.topic:
        must_conditions.append(models.FieldCondition(key="topic_slug", match=models.MatchValue(value=args.topic)))
    if args.year:
        must_conditions.append(models.FieldCondition(key="year", match=models.MatchValue(value=args.year)))
    if args.academic_year:
        must_conditions.append(models.FieldCondition(key="academic_year", match=models.MatchValue(value=args.academic_year)))
    if args.cohort:
        must_conditions.append(models.FieldCondition(key="cohorts", match=models.MatchValue(value=args.cohort)))
    q_filter = models.Filter(must=must_conditions) if must_conditions else None

    if q_sparse and not args.dense_only:
        res = client.query_points(
            collection_name=args.collection,
            prefetch=[
                models.Prefetch(query=q_dense, using="dense", filter=q_filter, limit=max(20, args.top_k * 4)),
                models.Prefetch(
                    query=models.SparseVector(indices=list(q_sparse.keys()), values=list(q_sparse.values())),
                    using="sparse",
                    filter=q_filter,
                    limit=max(20, args.top_k * 4),
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=args.top_k,
            with_payload=True,
        )
    else:
        res = client.query_points(
            collection_name=args.collection,
            query=q_dense,
            using="dense",
            query_filter=q_filter,
            limit=args.top_k,
            with_payload=True,
        )

    parents_map = load_parents_map(Path(args.parents))
    for rank, pt in enumerate(res.points, start=1):
        p = pt.payload or {}
        print(f"\n=== #{rank} (score={pt.score:.4f}) | {p.get('chunk_id')} [{p.get('chunk_type')}] ===")
        print(f"Tiêu đề: {p.get('target_title') or p.get('source_title')}")
        print(f"Chủ đề: {p.get('topic_slug')} | Năm: {p.get('year')} | Năm học: {p.get('academic_year')} | Khóa: {p.get('cohorts')}")
        print(f"Mục: {p.get('heading_path')}")
        print(f"Nguồn: {p.get('source_page_url')} -> {p.get('target_url')}")
        parent_obj = parents_map.get(p.get("parent_id", ""))
        snippet = (parent_obj or p).get("text", "")
        print(snippet[:500] + ("..." if len(snippet) > 500 else ""))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
