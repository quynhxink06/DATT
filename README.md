# data_thang_long

Kho tài liệu học vụ Trường Đại học Thăng Long (`thanglong.edu.vn/vi`) đã chuyển đổi sang định dạng **DOCX** và tổ chức theo **metadata từ CSV** phục vụ tìm kiếm và xây dựng hệ thống RAG tư vấn học vụ sinh viên.

## Cấu trúc thư mục

```text
data_thang_long/
├── Dockerfile                    # Đóng gói image Python 3.11 chạy Embedding, Auth, SQLite & FastAPI
├── docker-compose.yml            # Hạ tầng trọn gói: Qdrant + rag-indexer + rag-api (volumes bền vững)
├── .env.example                  # Cấu hình mẫu cổng, Qdrant, JWT Auth, Admin seed & Vertex AI
├── API_CONTRACT.md               # Đặc tả đầy đủ REST API cho Frontend Web & UI/UX Designer
├── app/
│   ├── rag_api.py                # FastAPI entrypoint (CORS, /health, /stats, /search + /api/* routers)
│   ├── rag_engine.py             # Lõi truy xuất Qdrant Hybrid RRF + Parent-Child + BAAI/bge-m3 local
│   ├── database.py               # SQLAlchemy + SQLite WAL mode bền vững (hỗ trợ đổi sang PostgreSQL)
│   ├── models.py                 # Bảng users, conversations, messages
│   ├── auth.py                   # Hash mật khẩu bcrypt, JWT Bearer, phân quyền student/admin & seed admin
│   ├── prompts.py                # System Prompt học vụ TLU, chuẩn hóa Citation [1],[2] & kiểm tra Grounding
│   ├── vertex_client.py          # Google Cloud Vertex AI (Gemini) kèm Mock Fallback khi chưa có key
│   └── routers/                  # Routers /api/auth/*, /api/conversations*, /api/chat, /api/admin/*
├── scripts/
│   ├── sync_csv_to_docx_git.py   # Script tải link từ CSV, chuyển DOCX, gắn metadata và đẩy Git
│   ├── build_rag_chunks.py       # Tách chunk cấu trúc + bảng Markdown + Parent-Child (0 token AI)
│   ├── embed_rag_local.py        # Embedding BAAI/bge-m3 100% local nạp vào Qdrant
│   ├── search_rag_local.py       # CLI truy vấn thử nghiệm Hybrid Dense + Sparse RRF
│   ├── test_rag_prompts.py       # Kiểm thử E2E 10 kịch bản học vụ & chống bịa đặt -> rag/prompt_test_report.md
│   ├── docker_ingest.sh          # Pipeline tự động chunk -> embed trong container rag-indexer
│   └── run_docker_rag.sh         # Script 1 lệnh vận hành Docker Compose + Qdrant
├── metadata/
│   ├── source_links.csv          # File CSV link nguồn đầu vào
│   ├── documents_index.csv       # Bảng chỉ mục tổng hợp để lọc/tra cứu nhanh
│   └── documents_index.jsonl     # Bản JSONL cùng metadata để nạp trực tiếp vào RAG
└── docs/
    └── <topic_slug>/             # Phân loại theo chủ đề (hoc-bong, hoc-phi, tot-nghiep, thi-va-danh-gia, ...)
        └── <year>/               # Phân loại theo năm văn bản/thông báo (2026, 2025, ...)
            ├── <doc_id>__<title_slug>.docx
            └── <doc_id>__<title_slug>.meta.json
```

Mỗi tệp `.docx` có:
1. **Core properties nhúng sẵn** (`title`, `subject`, `keywords`, `comments` chứa `doc_id`, `source_page_url`, `target_url`, `discovered_at`).
2. **Tệp sidecar `.meta.json`** cùng tên lưu đầy đủ metadata từ CSV (gồm danh sách tất cả bài đăng dẫn tới tài liệu đó nếu có nhiều nguồn).
3. **Chỉ mục trung tâm** tại `metadata/documents_index.csv` và `metadata/documents_index.jsonl` ghi rõ đường dẫn `.docx`, chủ đề, năm, URL nguồn, trạng thái chuyển đổi (`ok`, `needs_ocr`, `blocked`, `failed`).

## Chạy trên Windows Intel

Mở Docker Desktop ở chế độ Linux containers. Trong PowerShell:

```powershell
git clone -c core.longpaths=true https://github.com/doduy1911/data_thang_long.git
cd data_thang_long
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\start.ps1
```

Lệnh tải các image `linux/amd64` từ Docker Hub, đóng gói mã backend đang có trong repo trên image nền, tự tạo khóa JWT cục bộ và nạp kho tài liệu. Lần đầu cần Internet để tải mô hình embedding và có thể lâu trên CPU. Các lần sau dùng lại dữ liệu trong volume. Mở <http://localhost:3000> và đăng ký tài khoản. Muốn khởi tạo tài khoản quản trị, đặt `ADMIN_EMAIL` và `ADMIN_PASSWORD` trong `deploy/windows/.env` rồi chạy lại lệnh.

Để chuyển cả 7.322 điểm Qdrant, tài khoản và hội thoại từ bản sao đã bàn giao, dùng lệnh sau **thay cho lệnh khởi động lần đầu**. Chuyển gói dữ liệu qua kênh riêng.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\start.ps1 -BackupArchive "$HOME\Downloads\tlu-rag-windows-cd79703.tar.gz"
```

Thư mục `deploy/windows` dùng dự án Compose riêng. Nếu đã khởi tạo từ tài liệu trong Git và sau đó cần khôi phục bản sao, triển khai với tên dự án Compose mới để giữ dữ liệu của cả hai bản. Cấu hình Vertex AI có thể cấp riêng trong `deploy/windows/.env` và `deploy/windows/secrets/`.

## Cài đặt & chạy

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1. Chạy thử kiểm tra kế hoạch & sinh chỉ mục (không tải file)

```bash
python3 scripts/sync_csv_to_docx_git.py \
  --csv /duong/dan/toi/thanglong-links.csv \
  --repo-dir . \
  --dry-run
```

### 2. Tải, chuyển sang DOCX, tự động đẩy lên Git theo lô 50 tài liệu và xóa sạch local sau khi push xong

```bash
python3 scripts/sync_csv_to_docx_git.py \
  --csv /duong/dan/toi/thanglong-links.csv \
  --repo-dir . \
  --delay 1.5 \
  --push-git \
  --batch-size 50 \
  --cleanup-local
```

- **Tiết kiệm dung lượng:** mỗi tệp tải về (PDF/DOC/XLSX) được xóa ngay sau khi chuyển sang `.docx`; khi bật `--cleanup-local`, sau khi xác nhận `git push` đồng bộ 100% lên `origin/main`, script tự động xóa sạch toàn bộ thư mục repo local để không chiếm dung lượng máy.
- Script tự lưu checkpoint tại `.state/download_checkpoint.json` (đã bỏ qua trong `.gitignore`), chạy lại sẽ chỉ xử lý phần còn thiếu.
- Thêm `--include-pages` nếu muốn chuyển cả nội dung trang HTML (`link_type=page`) sang `.docx` (mặc định chỉ tải `embed` và `document`).
- Các tệp PDF scan không trích được chữ sẽ được gắn trạng thái `needs_ocr` trong `metadata/documents_index.csv` để xử lý OCR riêng, không bịa nội dung.
### 3. Tách chunk phục vụ RAG (thuần Python, không cần cài thư viện ngoài, 0 token AI)

```bash
python3 scripts/build_rag_chunks.py \
  --repo-dir . \
  --out-dir rag \
  --with-parents
```

- Chỉ đọc các tệp đạt QA (`status == "ok"` trong `metadata/documents_index.jsonl`), tự bỏ bảng metadata 7 dòng đầu trang, chuẩn hóa Unicode NFC và khử trùng nội dung theo `content_sha256`.
- Tự chia 3 nhóm: thông báo ngắn (`<= 800 token`) giữ nguyên 1 chunk; văn bản dài tách theo `Chương → Mục → Điều → Khoản` (450–700 token, overlap 100 token trong cùng mục); bảng Word (`w:tbl`) giữ nguyên cấu trúc Markdown/key-value và lặp lại tiêu đề cột khi chia lô dòng.
- Xuất `rag/chunks.jsonl` (có sẵn trường `embedding_text` đã ghép tiền tố ngữ cảnh + metadata `academic_year`, `cohorts`, `document_number`, `source_page_url`, `target_url`), `rag/parents.jsonl` (cho Parent-Child RAG) và `rag/chunks_summary.json`.
### 4. Embedding & truy vấn 100% LOCAL (không dùng API ngoài)

Mặc định dùng model **`BAAI/bge-m3`** chạy local (tự nhận CUDA / Apple Silicon MPS / CPU, sinh cả Dense 1024d + Sparse lexical cho Hybrid Search) và lưu vào **Qdrant local on-disk** (`rag/qdrant_db`, không cần Docker):

```bash
pip install -r requirements-rag.txt

# 1. Nạp embedding 100% local vào Qdrant (có checkpoint chạy tiếp nếu dừng)
python3 scripts/embed_rag_local.py \
  --chunks rag/chunks.jsonl \
  --qdrant-path rag/qdrant_db \
  --model BAAI/bge-m3 \
  --batch-size 16

# 2. Truy vấn thử nghiệm (hỗ trợ lọc theo chủ đề, năm, năm học, khóa)
python3 scripts/search_rag_local.py "học phí miễn giảm chuyển ngành K38" \
  --qdrant-path rag/qdrant_db \
  --topic hoc-phi \
  --cohort K38 \
  --top-k 5
```

- Nếu muốn nhẹ hơn trên máy không có GPU: đổi `--model intfloat/multilingual-e5-small --dense-only`.
- Nếu muốn tránh đẩy database vector lớn lên Git: thêm `rag/` vào `.gitignore` khi chạy trên máy cục bộ.

### 5. Triển khai trọn gói bằng Docker Compose + Qdrant (100% Local)

Hệ thống đã đóng gói sẵn 3 dịch vụ trong `docker-compose.yml` (**không gọi bất kỳ API embedding ngoài nào**):
- **`qdrant`** (`thanglong-qdrant`): Qdrant Vector Database chính thức, lưu trữ bền vững trên volume `qdrant_storage`, cổng `6333` (HTTP/Dashboard) & `6334` (gRPC), tích hợp sẵn healthcheck `/readyz`.
- **`rag-indexer`** (profile `ingest`): Mount read-only `./docs` và `./metadata`, tự động chạy `build_rag_chunks.py` → `embed_rag_local.py` nạp vector Dense (`1024d` Cosine) + Sparse (`IDF`) vào Qdrant; cache trọng số model HuggingFace trong volume `hf_cache` để các lần chạy sau không cần tải lại.
- **`rag-api`** (`thanglong-rag-api`): Dịch vụ FastAPI truy vấn Hybrid Search (Dense + Sparse RRF) kết hợp Parent-Child RAG và trích dẫn URL gốc tại cổng `8000`.

#### Vận hành 1 lệnh qua `scripts/run_docker_rag.sh`

```bash
# (Tùy chọn) Tạo file cấu hình riêng từ mẫu
cp .env.example .env

# 1. Chỉ bật Qdrant Vector DB (Dashboard tại http://localhost:6333/dashboard)
./scripts/run_docker_rag.sh qdrant

# 2. Tách chunk toàn bộ kho DOCX đạt QA & nạp embedding 100% local vào Qdrant
./scripts/run_docker_rag.sh ingest

# 3. Khởi động Qdrant + FastAPI RAG Service (Swagger UI tại http://localhost:8000/docs)
./scripts/run_docker_rag.sh up

# (Hoặc chạy trọn gói qdrant -> ingest -> up chỉ bằng 1 lệnh)
./scripts/run_docker_rag.sh full

# Kiểm tra trạng thái, xem log hoặc dừng hệ thống
./scripts/run_docker_rag.sh status
./scripts/run_docker_rag.sh logs
./scripts/run_docker_rag.sh down
```

#### Các API Endpoint chính (`rag-api`)

Xem tài liệu đặc tả chi tiết đầy đủ cho Frontend tại [`API_CONTRACT.md`](./API_CONTRACT.md).

- **Retrieval & Health (tương thích ngược):**
  - `GET http://localhost:8000/health`: Kiểm tra trạng thái Qdrant (`7.322` points), model BGE-M3 local, SQLite WAL và Vertex AI.
  - `GET http://localhost:8000/stats`: Thống kê cấu hình vector Dense + Sparse, payload index và parent sections.
  - `POST http://localhost:8000/search`: Truy vấn học vụ Hybrid RRF kèm bộ lọc metadata và trích dẫn nguồn:

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "quy định miễn giảm học phí và điều kiện xét học bổng K38",
    "top_k": 5,
    "topic_slug": "hoc-phi",
    "min_year": 2024,
    "include_parent": true
  }'
```

- **Auth, Hội thoại Chat RAG & Quản trị Admin (`/api/*`):**
  - **Auth JWT:** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` (tự động seed tài khoản Admin từ `ADMIN_EMAIL` / `ADMIN_PASSWORD` trong `.env`).
  - **Quản lý Lịch sử Hội thoại & Chat RAG:** `GET/POST /api/conversations` (tìm kiếm tiêu đề/tin nhắn, lọc `from_date`/`to_date`, phân trang), `GET /api/conversations/{id}`, `GET /api/conversations/{id}/messages`, `PATCH/DELETE /api/conversations/{id}`, `POST /api/chat` (tự động đẩy tối đa `CHAT_HISTORY_LIMIT=20` tin nhắn gần nhất theo thứ tự cũ → mới vào Vertex AI Gemini, tự ghép ngữ cảnh cho câu hỏi nối tiếp khi tìm Qdrant Hybrid RRF, và chạy chế độ `mock_no_vertex_key` khi chưa cấu hình Vertex key).
  - **Admin Dashboard (`role=admin`):** `GET /api/admin/overview`, `GET/PATCH/DELETE /api/admin/users`, `GET/PATCH/DELETE /api/admin/conversations` (lọc `user_id`, `q`, `from_date`, `to_date`), `GET /api/admin/conversations/{id}/messages`.

#### Agentic RAG

Đặt `AGENTIC_RAG_ENABLED=true` trong `.env` và tạo lại service `rag-api` bằng
`docker compose up -d --no-deps --build rag-api` để bật. Đặt lại `false` và tạo lại service để tắt.
Mặc định tính năng tắt. Cần cấu hình Vertex AI để điều phối. Nếu thiếu cấu hình và
`VERTEX_MOCK_FALLBACK=true`, API dùng chế độ trích xuất `mock_no_vertex_key` như trước.

Hai endpoint chat hiện tại dùng chung luồng. Câu đơn giản vẫn tra cứu một lượt. Trợ lý có thể hỏi
thêm khóa, ngành hoặc năm học khi cần chọn đúng văn bản. Với câu nhiều ý, trợ lý thực hiện tối đa
ba lượt tra cứu Qdrant chỉ đọc, giữ nguyên bộ lọc đã gửi và ghi rõ từng phần chưa xác minh được.

Chạy bộ hồi quy với `python -m unittest discover -s tests -v` sau khi cài hai file requirements.
Bộ kiểm thử dùng SQLite tạm, dữ liệu Qdrant riêng và phản hồi Vertex giả lập.

#### Kiểm thử Bộ Prompt Học vụ & Chống bịa đặt

```bash
python3 scripts/test_rag_prompts.py --api-url http://localhost:8000 --out rag/prompt_test_report.md
```


#   D A T T  
 #   D A T T  
 