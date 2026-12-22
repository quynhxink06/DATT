#!/usr/bin/env python3
"""
Embedding local hoặc Google Vertex AI cho kho chunk học vụ Đại học Thăng Long
từ `rag/chunks.jsonl` và nạp vào Qdrant.

Chế độ local dùng `BAAI/bge-m3`:
- Hỗ trợ tiếng Việt rất tốt, context dài tới 8.192 token.
- Sinh đồng thời Dense vector (1024d) + Sparse lexical weights (Hybrid Search) khi cài `FlagEmbedding`.
- Tự động fallback sang Dense-only với `sentence-transformers` nếu không cài `FlagEmbedding`.
- Tự nhận thiết bị: CUDA -> Apple Silicon MPS -> CPU.
- Có checkpoint để chạy nối tiếp nếu dừng giữa chừng.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
import random
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any


DEFAULT_MODEL = "BAAI/bge-m3"
DEFAULT_VERTEX_EMBED_MODEL = "gemini-embedding-001"
DEFAULT_COLLECTION = "thanglong_hoc_vu"
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.vertex_client import load_project_env, vertex_client  # noqa: E402


def resolve_embed_provider(provider: str | None, model_name: str) -> str:
    normalized = (provider or "auto").strip().lower()
    if normalized in {"vertex", "local"}:
        return normalized
    if normalized not in {"", "auto"}:
        raise ValueError(f"Provider embedding không hợp lệ: {provider!r}; hãy dùng auto, local hoặc vertex.")
    model = model_name.strip().lower()
    return "vertex" if model.startswith(("gemini-embedding", "text-embedding", "text-multilingual-embedding")) else "local"


def _positive_env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def chunk_id_to_uuid(chunk_id: str) -> str:
    """Chuyển `chunk_id` (vd: c1af7faa5d5f__c0000) thành UUID5 ổn định làm Qdrant Point ID."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"thanglong-rag:{chunk_id}"))


def build_chunk_payload(ch: dict[str, Any]) -> dict[str, Any]:
    """
    Chuẩn hóa payload lưu kèm mỗi vector point trong Qdrant.
    Thiết kế để lọc chính xác theo chủ đề, năm, năm học, khóa, loại chunk và trích dẫn nguồn.
    """
    year_raw = str(ch.get("year") or "").strip()
    year_int = int(year_raw) if year_raw.isdigit() else None

    source_pages = ch.get("source_pages") or []
    if not source_pages and ch.get("source_page_url"):
        source_pages = [
            {
                "source_page_url": ch.get("source_page_url", ""),
                "source_title": ch.get("source_title", ""),
            }
        ]

    return {
        # Định danh & liên kết Parent-Child
        "chunk_id": ch["chunk_id"],
        "parent_id": ch.get("parent_id", ""),
        "doc_id": ch["doc_id"],
        "chunk_index": int(ch.get("chunk_index", 0)),
        "chunk_type": ch.get("chunk_type", "section"),  # full_notice | section | table
        "content_sha256": ch.get("content_sha256", ""),
        # Nội dung văn bản phục vụ hiển thị & đưa vào prompt LLM
        "text": ch.get("text", ""),
        "embedding_text": ch.get("embedding_text", ""),
        "heading_path": ch.get("heading_path", ""),
        "token_count": int(ch.get("token_count", 0)),
        # Trường lọc học vụ (Metadata Filtering)
        "topic_slug": ch.get("topic_slug", ""),
        "topic": ch.get("topic", ""),
        "year": year_int,
        "year_str": year_raw,
        "academic_year": ch.get("academic_year", ""),
        "cohorts": list(ch.get("cohorts") or []),
        "document_number": ch.get("document_number", ""),
        "link_type": ch.get("link_type", ""),
        # Truy vết & trích dẫn nguồn (Citation)
        "source_title": ch.get("source_title", ""),
        "target_title": ch.get("target_title", ""),
        "source_page_url": ch.get("source_page_url", ""),
        "target_url": ch.get("target_url", ""),
        "docx_path": ch.get("docx_path", ""),
        "discovered_at": ch.get("discovered_at", ""),
        "extraction_method": ch.get("extraction_method", ""),
        # Bản sao / nhiều bài cùng trỏ tới 1 tài liệu
        "source_pages": source_pages,
        "duplicate_doc_ids": list(ch.get("duplicate_doc_ids") or []),
    }


def detect_device(requested: str) -> str:
    if requested != "auto":
        return requested
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass
    return "cpu"


class LocalEmbedder:
    """Wrapper thống nhất cho `FlagEmbedding` (Dense+Sparse) và `sentence-transformers` (Dense)."""

    def __init__(self, model_name: str, device: str, use_sparse: bool, max_length: int) -> None:
        self.model_name = model_name
        self.device = device
        self.max_length = max_length
        self.backend = ""
        self.supports_sparse = False
        self.dense_dim = 0
        self._model: Any = None

        if use_sparse and "bge-m3" in model_name.lower():
            try:
                from FlagEmbedding import BGEM3FlagModel

                use_fp16 = device in ("cuda", "mps")
                self._model = BGEM3FlagModel(model_name, use_fp16=use_fp16, device=device)
                self.backend = "flagembedding"
                self.supports_sparse = True
                self.dense_dim = 1024
                return
            except ImportError:
                print(
                    "[INFO] Chưa cài FlagEmbedding -> tự chuyển sang sentence-transformers (chỉ Dense). "
                    "Để bật Hybrid Dense+Sparse, cài thêm: pip install FlagEmbedding",
                    file=sys.stderr,
                )

        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name, device=device)
        self._model.max_seq_length = max_length
        self.backend = "sentence_transformers"
        self.supports_sparse = False
        self.dense_dim = int(self._model.get_sentence_embedding_dimension())

    def encode_batch(
        self, texts: list[str], batch_size: int, *, task_type: str = "RETRIEVAL_DOCUMENT"
    ) -> tuple[list[list[float]], list[dict[int, float]] | None]:
        if self.backend == "flagembedding":
            out = self._model.encode(
                texts,
                batch_size=batch_size,
                max_length=self.max_length,
                return_dense=True,
                return_sparse=True,
                return_colbert_vecs=False,
            )
            dense_vecs = [vec.tolist() for vec in out["dense_vecs"]]
            sparse_list: list[dict[int, float]] = []
            for lex in out["lexical_weights"]:
                # Chuyển token_id -> int và weight -> float cho Qdrant SparseVector
                sparse_list.append({int(k): float(v) for k, v in lex.items() if float(v) > 0.0})
            return dense_vecs, sparse_list

        vecs = self._model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [v.tolist() for v in vecs], None


class VertexEmbedder:
    """Google Vertex AI embedder; sends one input text per request."""

    _NATIVE_DIMS = {
        "gemini-embedding-001": 3072,
        "text-embedding-004": 768,
        "text-embedding-005": 768,
        "text-multilingual-embedding-002": 768,
    }

    def __init__(
        self,
        model_name: str = DEFAULT_VERTEX_EMBED_MODEL,
        output_dim: int | None = None,
        concurrency: int = 4,
        client: Any = None,
    ) -> None:
        self.model_name = model_name or DEFAULT_VERTEX_EMBED_MODEL
        self.device = "vertex"
        self.backend = "vertex_ai"
        self.supports_sparse = False
        configured_dim = output_dim
        if configured_dim is None:
            try:
                configured_dim = int(os.getenv("EMBED_OUTPUT_DIM", "0"))
            except ValueError:
                configured_dim = 0
        self.output_dimensionality = configured_dim if configured_dim and configured_dim > 0 else None
        self.concurrency = max(1, int(concurrency or _positive_env_int("VERTEX_EMBED_CONCURRENCY", 4)))
        self._client = client
        self._thread_local = threading.local()
        self._dense_dim = self.output_dimensionality or self._NATIVE_DIMS.get(self.model_name.rsplit("/", 1)[-1]) or 0

    @property
    def dense_dim(self) -> int:
        if not self._dense_dim:
            vectors, _ = self.encode_batch(["dimension probe"], batch_size=1)
            self._dense_dim = len(vectors[0])
        return self._dense_dim

    def _get_thread_client_and_types(self) -> tuple[Any, Any]:
        try:
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError("Thiếu thư viện google-genai; hãy cài đặt google-genai để dùng Vertex AI Embedding.") from exc
        try:
            if self._client is not None:
                client = self._client
            else:
                client = getattr(self._thread_local, "client", None)
                if client is None:
                    create_client = getattr(vertex_client, "create_sdk_client", None)
                    client = create_client() if callable(create_client) else vertex_client._get_sdk_client()
                    self._thread_local.client = client
        except ImportError as exc:
            raise RuntimeError("Thiếu thư viện google-genai; hãy cài đặt google-genai để dùng Vertex AI Embedding.") from exc
        except RuntimeError as exc:
            credentials_path = vertex_client.credentials_path
            if credentials_path and not Path(credentials_path).is_file():
                raise RuntimeError(
                    f"Không tìm thấy file credentials tại GOOGLE_APPLICATION_CREDENTIALS={credentials_path}. "
                    "Hãy sửa đường dẫn trong .env."
                ) from exc
            raise
        return client, types

    @staticmethod
    def _exception_chain(exc: BaseException):
        seen: set[int] = set()
        current: BaseException | None = exc
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            yield current
            current = current.__cause__ or current.__context__

    @classmethod
    def _is_transport_error(cls, exc: Exception) -> bool:
        transport_types = {
            "ConnectError", "ReadError", "WriteError", "RemoteProtocolError", "PoolTimeout",
            "ConnectTimeout", "ReadTimeout", "TimeoutException", "TransportError", "SSLError",
            "ConnectionResetError", "BrokenPipeError", "TimeoutError",
        }
        transport_messages = (
            "UNEXPECTED_EOF_WHILE_READING", "EOF OCCURRED", "CONNECTION RESET",
            "SERVER DISCONNECTED", "TIMED OUT", "BROKEN PIPE",
        )
        for chained in cls._exception_chain(exc):
            if any(base.__name__ in transport_types for base in type(chained).__mro__):
                return True
            if any(message in str(chained).upper() for message in transport_messages):
                return True
        return False

    @classmethod
    def _is_retryable(cls, exc: Exception) -> bool:
        if cls._is_transport_error(exc):
            return True
        retry_tokens = (
            "429", "RESOURCE_EXHAUSTED", "500", "502", "503", "504",
            "UNAVAILABLE", "DEADLINE_EXCEEDED",
        )
        for chained in cls._exception_chain(exc):
            code = getattr(chained, "code", "")
            try:
                code = code() if callable(code) else code
            except Exception:
                code = ""
            text = f"{code} {getattr(chained, 'status_code', '')} {chained}".upper()
            if any(token in text for token in retry_tokens):
                return True
        return False

    def _reset_thread_client(self) -> None:
        if self._client is not None:
            return
        client = getattr(self._thread_local, "client", None)
        if client is not None:
            close = getattr(client, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass
            try:
                del self._thread_local.client
            except AttributeError:
                pass

    def _embed_one(self, text: str, task_type: str) -> list[float]:
        for attempt in range(6):
            try:
                client, types = self._get_thread_client_and_types()
                config_fields = getattr(types.EmbedContentConfig, "model_fields", {})
                config_args: dict[str, Any] = {"task_type": task_type}
                if self.output_dimensionality is not None:
                    config_args["output_dimensionality"] = self.output_dimensionality
                if "auto_truncate" in config_fields:
                    config_args["auto_truncate"] = True
                config = types.EmbedContentConfig(**config_args)
                response = client.models.embed_content(
                    model=self.model_name,
                    contents=text,
                    config=config,
                )
                values = response.embeddings[0].values
                vector = [float(value) for value in values]
                native_dim = self._NATIVE_DIMS.get(self.model_name.rsplit("/", 1)[-1])
                if (
                    self.output_dimensionality is not None
                    and native_dim is not None
                    and self.output_dimensionality < native_dim
                ):
                    norm = math.sqrt(sum(value * value for value in vector))
                    if norm:
                        vector = [value / norm for value in vector]
                return vector
            except Exception as exc:
                if attempt == 5 or not self._is_retryable(exc):
                    raise
                if self._is_transport_error(exc):
                    self._reset_thread_client()
                time.sleep(min(16.0, 0.5 * (2**attempt)) + random.uniform(0.0, 0.25))
        raise RuntimeError("Vertex AI không trả về embedding.")

    def encode_batch(
        self,
        texts: list[str],
        batch_size: int,
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> tuple[list[list[float]], None]:
        if not texts:
            return [], None
        workers = min(self.concurrency, len(texts))
        if workers == 1:
            vectors = [self._embed_one(text, task_type) for text in texts]
            if vectors and self.output_dimensionality is None:
                self._dense_dim = len(vectors[0])
            return vectors, None
        with ThreadPoolExecutor(max_workers=workers) as executor:
            vectors = list(executor.map(lambda text: self._embed_one(text, task_type), texts))
        if vectors and self.output_dimensionality is None:
            self._dense_dim = len(vectors[0])
        return vectors, None


def create_embedder(
    provider: str | None,
    model_name: str,
    *,
    device: str = "cpu",
    use_sparse: bool = True,
    max_length: int = 1024,
    output_dim: int = 0,
    concurrency: int = 4,
) -> LocalEmbedder | VertexEmbedder:
    resolved = resolve_embed_provider(provider, model_name)
    if resolved == "vertex":
        return VertexEmbedder(
            model_name=model_name or DEFAULT_VERTEX_EMBED_MODEL,
            output_dim=output_dim,
            concurrency=concurrency,
        )
    return LocalEmbedder(model_name=model_name or DEFAULT_MODEL, device=device, use_sparse=use_sparse, max_length=max_length)


def load_chunks(chunks_path: Path, limit: int = 0) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
            if limit > 0 and len(items) >= limit:
                break
    return items


def ensure_qdrant_collection(client: Any, collection: str, dense_dim: int, enable_sparse: bool, recreate: bool) -> None:
    from qdrant_client import models

    exists = client.collection_exists(collection)
    if exists and recreate:
        client.delete_collection(collection)
        exists = False
    elif exists:
        info = client.get_collection(collection)
        vectors = info.config.params.vectors
        dense_params = vectors.get("dense") if isinstance(vectors, dict) else vectors
        current_dim = dense_params.get("size") if isinstance(dense_params, dict) else getattr(dense_params, "size", None)
        if current_dim != dense_dim:
            raise ValueError(
                f"Collection `{collection}` đang có vector dense kích thước {current_dim}, "
                f"nhưng embedder hiện tại tạo {dense_dim}. Hãy chạy lại với --recreate để tạo collection đúng kích thước."
            )

    if not exists:
        vectors_config = {
            "dense": models.VectorParams(size=dense_dim, distance=models.Distance.COSINE)
        }
        sparse_config = (
            {"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)}
            if enable_sparse
            else None
        )
        client.create_collection(
            collection_name=collection,
            vectors_config=vectors_config,
            sparse_vectors_config=sparse_config,
        )

    # Tạo payload index cho các trường lọc phổ biến (hỗ trợ cả Qdrant server & local)
    for field_name, schema_type in (
        ("doc_id", models.PayloadSchemaType.KEYWORD),
        ("topic_slug", models.PayloadSchemaType.KEYWORD),
        ("year", models.PayloadSchemaType.INTEGER),
        ("academic_year", models.PayloadSchemaType.KEYWORD),
        ("cohorts", models.PayloadSchemaType.KEYWORD),
        ("chunk_type", models.PayloadSchemaType.KEYWORD),
    ):
        try:
            client.create_payload_index(
                collection_name=collection,
                field_name=field_name,
                field_schema=schema_type,
            )
        except Exception:
            pass


def main() -> int:
    load_project_env(ROOT_DIR)
    parser = argparse.ArgumentParser(
        description="Tạo embedding local hoặc Google Vertex AI từ rag/chunks.jsonl và nạp vào Qdrant."
    )
    parser.add_argument("--chunks", default="rag/chunks.jsonl", help="Đường dẫn file chunks.jsonl")
    parser.add_argument("--qdrant-path", default="rag/qdrant_db", help="Thư mục lưu Qdrant local on-disk")
    parser.add_argument("--qdrant-url", default=os.getenv("QDRANT_URL", ""), help="URL Qdrant server nếu dùng server thay vì local path")
    parser.add_argument("--collection", default=os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION), help=f"Tên collection (mặc định: {DEFAULT_COLLECTION})")
    parser.add_argument("--provider", choices=["auto", "local", "vertex"], default=os.getenv("EMBED_PROVIDER", "auto"))
    parser.add_argument("--model", default=os.getenv("EMBED_MODEL", ""), help="Tên model embedding")
    parser.add_argument("--device", default="auto", choices=["auto", "cuda", "mps", "cpu"], help="Thiết bị chạy model")
    parser.add_argument("--batch-size", type=int, default=_positive_env_int("EMBED_BATCH_SIZE", 16), help="Số chunk mỗi batch embedding")
    parser.add_argument("--output-dim", type=int, default=int(os.getenv("EMBED_OUTPUT_DIM", "0") or "0"), help="Số chiều embedding Vertex (0 = native)")
    parser.add_argument("--concurrency", type=int, default=_positive_env_int("VERTEX_EMBED_CONCURRENCY", 4), help="Số request Vertex đồng thời")
    parser.add_argument("--max-length", type=int, default=1024, help="Độ dài token tối đa truyền vào model (BGE-M3 tối đa 8192)")
    parser.add_argument("--dense-only", action="store_true", help="Chỉ tạo Dense vector (bỏ Sparse)")
    parser.add_argument("--recreate", action="store_true", help="Xóa collection cũ và tạo lại từ đầu")
    parser.add_argument("--limit", type=int, default=0, help="Giới hạn số chunk để chạy thử (0 = tất cả)")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra chunks.jsonl và in mẫu payload, không tải model")
    args = parser.parse_args()
    model_name = args.model.strip()
    if not model_name:
        model_name = DEFAULT_VERTEX_EMBED_MODEL if args.provider == "vertex" else DEFAULT_MODEL
    resolved_provider = resolve_embed_provider(args.provider, model_name)

    chunks_path = Path(args.chunks).resolve()
    if not chunks_path.exists():
        print(f"[ERROR] Không tìm thấy file chunks: {chunks_path}. Hãy chạy scripts/build_rag_chunks.py trước.", file=sys.stderr)
        return 1

    chunks = load_chunks(chunks_path, limit=args.limit)
    print(f"[INFO] Đọc được {len(chunks)} chunks từ {chunks_path}")
    if not chunks:
        return 0

    if args.dry_run:
        sample_payload = build_chunk_payload(chunks[0])
        sample_preview = {
            **sample_payload,
            "text": sample_payload["text"][:200] + ("..." if len(sample_payload["text"]) > 200 else ""),
            "embedding_text": sample_payload["embedding_text"][:200] + ("..." if len(sample_payload["embedding_text"]) > 200 else ""),
        }
        print("[DRY-RUN] Mẫu point_id & payload cho chunk đầu tiên:")
        print(json.dumps({"point_id": chunk_id_to_uuid(chunks[0]["chunk_id"]), "payload": sample_preview}, ensure_ascii=False, indent=2))
        return 0

    ckpt_path = chunks_path.parent / ".embed_checkpoint.json"
    done_hashes: dict[str, str] = {}
    if ckpt_path.exists() and not args.recreate:
        done_hashes = json.loads(ckpt_path.read_text(encoding="utf-8"))

    # Lọc các chunk chưa embed hoặc đã đổi nội dung
    pending: list[tuple[dict[str, Any], str]] = []
    for ch in chunks:
        emb_txt = ch.get("embedding_text") or ch.get("text") or ""
        h = hashlib.sha1(
            f"{resolved_provider}|{model_name}|{args.output_dim or 'native'}|{emb_txt}".encode("utf-8")
        ).hexdigest()[:16]
        if done_hashes.get(ch["chunk_id"]) != h:
            pending.append((ch, h))

    print(f"[INFO] Cần embed mới: {len(pending)} / {len(chunks)} chunks (bỏ qua {len(chunks) - len(pending)} chunk đã xong)")
    if not pending:
        return 0

    device = detect_device(args.device) if resolved_provider == "local" else "vertex"
    print(f"[INFO] Đang khởi tạo embedder `{model_name}` qua provider `{resolved_provider}` trên `{device}`...")
    t0 = time.time()
    embedder = create_embedder(
        provider=resolved_provider,
        model_name=model_name,
        device=device,
        use_sparse=not args.dense_only,
        max_length=args.max_length,
        output_dim=args.output_dim,
        concurrency=args.concurrency,
    )
    print(
        f"[INFO] Nạp model xong sau {time.time() - t0:.1f}s | backend={embedder.backend} | "
        f"dense_dim={embedder.dense_dim} | sparse={embedder.supports_sparse}"
    )

    from qdrant_client import QdrantClient, models

    if args.qdrant_url:
        client = QdrantClient(url=args.qdrant_url)
    else:
        qpath = Path(args.qdrant_path).resolve()
        qpath.mkdir(parents=True, exist_ok=True)
        client = QdrantClient(path=str(qpath))

    ensure_qdrant_collection(
        client,
        collection=args.collection,
        dense_dim=embedder.dense_dim,
        enable_sparse=embedder.supports_sparse,
        recreate=args.recreate,
    )

    start_ts = time.time()
    total = len(pending)
    for i in range(0, total, args.batch_size):
        batch = pending[i : i + args.batch_size]
        texts = [ch.get("embedding_text") or ch.get("text") or "" for ch, _ in batch]
        dense_vecs, sparse_vecs = embedder.encode_batch(
            texts, batch_size=args.batch_size, task_type="RETRIEVAL_DOCUMENT"
        )

        points = []
        for idx, ((ch, h), d_vec) in enumerate(zip(batch, dense_vecs)):
            vector_obj: dict[str, Any] = {"dense": d_vec}
            if sparse_vecs is not None:
                sp = sparse_vecs[idx]
                vector_obj["sparse"] = models.SparseVector(
                    indices=list(sp.keys()),
                    values=list(sp.values()),
                )
            points.append(
                models.PointStruct(
                    id=chunk_id_to_uuid(ch["chunk_id"]),
                    vector=vector_obj,
                    payload=build_chunk_payload(ch),
                )
            )

        client.upsert(collection_name=args.collection, points=points)
        for ch, h in batch:
            done_hashes[ch["chunk_id"]] = h
        ckpt_path.write_text(json.dumps(done_hashes, ensure_ascii=False), encoding="utf-8")

        done_n = min(i + len(batch), total)
        elapsed = time.time() - start_ts
        rate = done_n / max(elapsed, 0.1)
        eta = (total - done_n) / max(rate, 0.01)
        print(f"[{done_n}/{total}] {done_n / total * 100:.1f}% | {rate:.1f} chunks/s | ETA ~{eta:.0f}s")

    print(f"[DONE] Đã nạp xong {total} chunks vào collection `{args.collection}` trong {time.time() - start_ts:.1f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
