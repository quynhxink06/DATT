# API Contract — Backend Tư vấn Học vụ Đại học Thăng Long (TLU RAG v2.0)

Tài liệu đặc tả API dành cho **Frontend Web & UI/UX Designer** kết nối trực tiếp tới dịch vụ `rag-api`.

---

## 1. Thông tin chung

- **Base URL (Local Docker):** `http://localhost:8000`
- **Swagger UI / OpenAPI JSON:** `http://localhost:8000/docs` · `http://localhost:8000/openapi.json`
- **CORS mặc định:** `http://localhost:3000`, `http://localhost:5173` (tùy chỉnh qua biến `CORS_ORIGINS` trong `.env`)
- **Định dạng dữ liệu:** `Content-Type: application/json; charset=utf-8`
- **Cơ chế xác thực:** JWT Bearer Token qua header:
  ```http
  Authorization: Bearer <access_token>
  ```
- **Tài khoản Admin seed mặc định (môi trường dev local từ `.env.example`):**
  - `email`: `admin@thanglong.edu.vn`
  - `password`: `Admin@TLU2026!`
- **Danh sách `topic_slug` hợp lệ trong kho tài liệu Qdrant (`thanglong_hoc_vu` — 7.322 chunks):**
  - `hoc-bong` — Học bổng & khen thưởng
  - `hoc-phi` — Học phí & miễn giảm
  - `hoc-vu` — Thông báo học vụ chung, khám sức khỏe, công tác sinh viên
  - `dang-ky-hoc-va-lich-hoc` — Đăng ký học, thời khóa biểu, thay đổi phòng học
  - `thi-va-danh-gia` — Lịch thi, danh sách thi, thi chứng chỉ/TOPIK
  - `tot-nghiep` — Xét tốt nghiệp, chuẩn đầu ra, lễ trao bằng
  - `quy-che-quy-dinh` — Quy chế đào tạo tín chỉ, quy định nhà trường
  - `tuyen-sinh-sau-dai-hoc` — Tuyển sinh cao học / Thạc sĩ

### Mã lỗi HTTP chuẩn
All lỗi trả về JSON `{"detail": "Thông báo lỗi tiếng Việt rõ ràng"}`:
- `400 Bad Request` — Hành động không hợp lệ (ví dụ: admin tự xóa hoặc tự khóa chính mình)
- `401 Unauthorized` — Thiếu token, token hết hạn hoặc sai email/mật khẩu
- `403 Forbidden` — Tài khoản bị khóa (`is_active=false`) hoặc không đủ quyền `admin`
- `404 Not Found` — Không tìm thấy user / cuộc trò chuyện / collection
- `409 Conflict` — Email đăng ký đã tồn tại
- `422 Unprocessable Entity` — Dữ liệu đầu vào thiếu hoặc sai kiểu

---

## 2. Auth Endpoints (`/api/auth/*`)

### 2.1. Đăng ký sinh viên — `POST /api/auth/register`
Tạo tài khoản mới với `role = "student"`, `is_active = true` và trả luôn JWT để đăng nhập ngay.

**Request Body:**
```json
{
  "email": "sv.a45123@thanglong.edu.vn",
  "password": "MatKhauAnToan123!",
  "full_name": "Nguyễn Văn An",
  "student_code": "A45123"
}
```
*(Trường `student_code` là tùy chọn, có thể `null`.)*

**Response `201 Created`:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 604800,
  "user": {
    "id": "9f2a8b1e-4c72-4e11-9c2a-8a73a1d23456",
    "email": "sv.a45123@thanglong.edu.vn",
    "full_name": "Nguyễn Văn An",
    "student_code": "A45123",
    "role": "student",
    "is_active": true,
    "created_at": "2026-12-11T02:45:00+00:00",
    "updated_at": "2026-12-11T02:45:00+00:00"
  }
}
```

### 2.2. Đăng nhập — `POST /api/auth/login`
Chặn đăng nhập (`403`) nếu tài khoản bị admin khóa (`is_active = false`).

**Request Body:**
```json
{
  "email": "sv.a45123@thanglong.edu.vn",
  "password": "MatKhauAnToan123!"
}
```

**Response `200 OK`:** Giống hệt cấu trúc `201` của `/api/auth/register`.

### 2.3. Lấy hồ sơ phiên hiện tại — `GET /api/auth/me`
- **Auth:** Yêu cầu Bearer Token.
- **Response `200 OK`:** Object `user` như trên.

---

## 3. Quản lý Cuộc trò chuyện & Chat RAG (`/api/conversations*`, `/api/chat`)
*Tất cả endpoints mục này yêu cầu Bearer Token (`student` hoặc `admin`).*

### 3.1. Danh sách cuộc trò chuyện của tôi — `GET /api/conversations`
- **Query Params:**
  - `q` *(tìm theo tiêu đề hội thoại hoặc nội dung tin nhắn, tùy chọn)*
  - `from_date`, `to_date` *(lọc theo khoảng ngày `YYYY-MM-DD` hoặc ISO-8601, tùy chọn)*
  - `page`, `page_size` *(hoặc `limit=50`, `offset=0`)*
- **Response `200 OK`:**
```json
{
  "items": [
    {
      "id": "c71c3a10-12a4-4f9b-8789-0234abcd5678",
      "user_id": "9f2a8b1e-4c72-4e11-9c2a-8a73a1d23456",
      "title": "Điều kiện xét học bổng khuyến khích học tập",
      "created_at": "2026-12-11T02:46:00+00:00",
      "updated_at": "2026-12-11T02:46:12+00:00",
      "message_count": 2,
      "last_message_preview": "Dựa trên kho tài liệu học vụ Trường Đại học Thăng Long..."
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0,
  "page": 1,
  "page_size": 50,
  "total_pages": 1
}
```

### 3.2. Tạo cuộc trò chuyện mới — `POST /api/conversations`
- **Request Body:** `{"title": "Tư vấn học kỳ 1 năm 2026-2027"}` *(tùy chọn; để trống mặc định là `"Cuộc trò chuyện mới"`)*
- **Response `201 Created`:** Object `conversation` kèm `message_count: 0`.

### 3.3. Lấy toàn bộ tin nhắn trong cuộc trò chuyện — `GET /api/conversations/{conversation_id}/messages`
- **Quyền:** Chỉ chủ sở hữu cuộc trò chuyện hoặc `admin`.
- **Response `200 OK`:**
```json
{
  "conversation": {
    "id": "c71c3a10-12a4-4f9b-8789-0234abcd5678",
    "user_id": "9f2a8b1e-4c72-4e11-9c2a-8a73a1d23456",
    "title": "Điều kiện xét học bổng khuyến khích học tập",
    "created_at": "2026-12-11T02:46:00+00:00",
    "updated_at": "2026-12-11T02:46:12+00:00",
    "message_count": 2
  },
  "messages": [
    {
      "id": "m1...",
      "conversation_id": "c71c3a10-12a4-4f9b-8789-0234abcd5678",
      "role": "user",
      "content": "Điều kiện xét học bổng khuyến khích học tập là gì?",
      "citations": [],
      "filters": {"top_k": 5, "topic_slug": "hoc-bong"},
      "model_used": null,
      "prompt_tokens": null,
      "completion_tokens": null,
      "created_at": "2026-12-11T02:46:01+00:00"
    },
    {
      "id": "m2...",
      "conversation_id": "c71c3a10-12a4-4f9b-8789-0234abcd5678",
      "role": "assistant",
      "content": "Theo Quy chế xét, cấp học bổng của Trường Đại học Thăng Long [1]...",
      "citations": [
        {
          "index": 1,
          "doc_id": "8eb323ab9015",
          "chunk_id": "8eb323ab9015__c0002",
          "title": "QUYẾT ĐỊNH Ban hành Quy chế xét, cấp học bổng cho sinh viên hệ đại học chính quy Trường Đại học Thăng Long",
          "source_title": "THÔNG BÁO V/v xét học bổng cho sinh viên nhân ngày thành lập Trường 15/12 năm 2026 - Thang Long University",
          "target_title": "QUYẾT ĐỊNH Ban hành Quy chế xét, cấp học bổng cho sinh viên hệ đại học chính quy Trường Đại học Thăng Long",
          "topic_slug": "hoc-bong",
          "year": 2026,
          "academic_year": "2026-2027",
          "cohorts": [],
          "document_number": "",
          "heading_path": "Điều 3. Phân loại học bổng",
          "source_page_url": "https://thanglong.edu.vn/vi/thong-bao/...",
          "target_url": "https://drive.google.com/file/d/.../view",
          "docx_path": "docs/hoc-bong/2026/8eb323ab9015__....docx",
          "score": 0.75,
          "snippet": "Điều 3. Phân loại học bổng 1. Học bổng khuyến khích học tập..."
        }
      ],
      "filters": {"top_k": 5, "topic_slug": "hoc-bong"},
      "model_used": "gemini-2.5-flash",
      "prompt_tokens": 1820,
      "completion_tokens": 410,
      "created_at": "2026-12-11T02:46:12+00:00"
    }
  ]
}
```

### 3.4. Đổi tiêu đề cuộc trò chuyện — `PATCH /api/conversations/{conversation_id}`
- **Request Body:** `{"title": "Học bổng KKHT 2026"}`
- **Response `200 OK`:** Object `conversation` đã cập nhật.

### 3.5. Xóa cuộc trò chuyện — `DELETE /api/conversations/{conversation_id}`
- **Response `200 OK`:** `{"status": "deleted", "id": "<conversation_id>"}`

### 3.6. Gửi tin nhắn Chat RAG — `POST /api/chat` *(hoặc `POST /api/conversations/{conversation_id}/chat`)*
- Nếu `conversation_id` để trống/`null`, Backend tự động tạo cuộc trò chuyện mới với tiêu đề rút gọn từ câu hỏi và trả về `conversation_id` mới để Frontend chuyển route mượt như ChatGPT.
- **Tự động đẩy tối đa `CHAT_HISTORY_LIMIT` (mặc định `20`) tin nhắn gần nhất làm `history` gửi tới AI:**
  - Trước khi gọi Vertex AI, Backend truy vấn tối đa `20` tin nhắn gần nhất của `conversation_id` (trước tin nhắn mới nhất), sắp đúng thứ tự thời gian **từ cũ → mới**, và truyền trực tiếp vào multi-turn `contents` của Vertex AI Gemini để AI nhớ trọn mạch hội thoại.
  - Khi sinh viên hỏi câu nối tiếp ngắn (ví dụ *"Thế còn K37 thì sao?"*, *"Hạn nộp là bao giờ?"*), Backend tự động ghép thêm ngữ cảnh từ 1–2 câu hỏi gần nhất (`retrieval.effective_query`, `retrieval.query_contextualized = true`) khi tìm trên Qdrant để RAG không mất mạch chủ đề.
  - Phản hồi luôn trả rõ `history_messages_used` (0..20) để Frontend hiển thị hoặc kiểm chứng.
- Luồng: **Lấy tối đa 20 tin nhắn lịch sử (`cũ → mới`)** → **Ghép ngữ cảnh câu hỏi nối tiếp & Qdrant Hybrid Search (`BAAI/bge-m3` Dense + Sparse RRF) + Parent Context** → **Đánh giá Grounding & Dựng System Prompt `[1], [2]...`** → **Gọi Google Cloud Vertex AI (`gemini-2.5-flash`)** *(hoặc tự động fallback `mode = "mock_no_vertex_key"` nếu chưa cấu hình key)* → **Lưu SQLite & trả kết quả**.

**Request Body:**
```json
{
  "conversation_id": null,
  "message": "Lịch khám sức khỏe sinh viên khóa 36 như thế nào?",
  "top_k": 5,
  "topic_slug": null,
  "year": null,
  "min_year": null,
  "academic_year": null,
  "cohort": null,
  "dense_only": false,
  "include_history": true,
  "history_limit": 20
}
```

**Response `200 OK`:**
```json
{
  "conversation_id": "c71c3a10-12a4-4f9b-8789-0234abcd5678",
  "conversation": {
    "id": "c71c3a10-12a4-4f9b-8789-0234abcd5678",
    "user_id": "9f2a8b1e-...",
    "title": "Lịch khám sức khỏe sinh viên khóa 36 như thế nào?",
    "created_at": "...",
    "updated_at": "...",
    "message_count": 2
  },
  "answer": "Dựa trên thông báo khám sức khỏe của Trường Đại học Thăng Long [1], [2]...",
  "mode": "vertex_ai | mock_no_vertex_key",
  "model_used": "gemini-2.5-flash | mock-extractive-rag (no-vertex-key)",
  "history_messages_used": 0,
  "history_limit": 20,
  "citations": [
    {
      "index": 1,
      "doc_id": "fdc6637eda44",
      "chunk_id": "fdc6637eda44__c0000",
      "title": "THÔNG BÁO Khám sức khoẻ cho sinh viên K33 - K36",
      "year": 2026,
      "academic_year": "2024-2025",
      "heading_path": "...",
      "source_page_url": "https://thanglong.edu.vn/vi/thong-bao/...",
      "target_url": "https://drive.google.com/file/d/.../preview",
      "score": 0.75,
      "snippet": "..."
    }
  ],
  "user_message": { "...": "Message object đã lưu trong DB" },
  "assistant_message": { "...": "Message object kèm citations & history_messages_used" },
  "generation": {
    "mode": "mock_no_vertex_key",
    "model_used": "mock-extractive-rag (no-vertex-key)",
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "vertex_configured": false,
    "fallback_reason": "no_vertex_key",
    "history_messages_used": 0,
    "history_limit": 20
  },
  "retrieval": {
    "collection": "thanglong_hoc_vu",
    "search_mode": "hybrid_rrf",
    "top_k": 5,
    "total_hits": 5,
    "took_ms": 215.4,
    "history_messages_used": 0,
    "effective_query": "Lịch khám sức khỏe sinh viên khóa 36 như thế nào?",
    "query_contextualized": false,
    "grounding": {
      "is_grounded": true,
      "reason": "ok",
      "keyword_overlap_ratio": 1.0,
      "matched_keywords": ["lịch", "khám", "sức", "khỏe", "khóa", "36"],
      "missing_anchors": []
    },
    "filters": {"top_k": 5}
  }
}
```

---

### Agentic RAG trong hai endpoint chat

Khi bật `AGENTIC_RAG_ENABLED=true` và đã cấu hình Vertex AI, cả `POST /api/chat` và
`POST /api/conversations/{id}/chat` chấp nhận cùng request và trả các trường hiện tại.
`retrieval.agent` là trường bổ sung gồm:

- `outcome` có giá trị `direct`, `clarify` hoặc `searched`.
- `search_attempts` đếm số lượt truy xuất đã gọi, kể cả lượt lỗi, tối đa 3.
- `stop_reason` là `null` hoặc một trong các giá trị `finished`, `budget_exhausted`, `repeated_query`,
  `search_error`, `model_timeout`, `model_error`, `invalid_model_output`.

Câu hỏi bổ sung có thể gộp các trường còn thiếu trong một tin nhắn trợ lý,
với `citations: []` và `search_attempts: 0`.
Khi tổng hợp nhiều lượt, `total_hits` đếm các đoạn văn bản khác nhau đã thu thập,
`took_ms` cộng thời gian của các lượt tra cứu thành công và `citations` chứa các nguồn được dẫn,
đánh số liên tục theo thứ tự xuất hiện trong `answer`.
Phần thiếu căn cứ được ghi trong `answer`. Khi tắt hoặc chạy `mock_no_vertex_key`, trường
`retrieval.agent` vắng mặt.

## 4. Quản trị Admin Endpoints (`/api/admin/*`)
*Bắt buộc Bearer Token của tài khoản có `role == "admin"` (trả `403` nếu là `student`).*

### 4.1. Thống kê tổng quan Dashboard — `GET /api/admin/overview`
```json
{
  "users": 12,
  "active_users": 11,
  "inactive_users": 1,
  "admin_users": 1,
  "student_users": 11,
  "conversations": 34,
  "messages": 128,
  "qdrant_points": 7322,
  "vertex_ai": "mock_mode",
  "qdrant_details": {
    "connected": true,
    "collection": "thanglong_hoc_vu",
    "collection_exists": true,
    "points_count": 7322,
    "status": "green",
    "error": null
  },
  "vertex_ai_details": {
    "status": "mock_mode",
    "configured": false,
    "auth_method": "none",
    "project_id": null,
    "location": "asia-southeast1",
    "model": "gemini-2.5-flash",
    "mock_fallback_enabled": true,
    "credentials_file_exists": false
  }
}
```

### 4.2. Danh sách & Tìm kiếm User — `GET /api/admin/users`
- **Query Params:** `q` *(tìm theo email, họ tên, mã SV)*, `role` (`student`|`admin`), `is_active` (`true`|`false`), `page=1`, `page_size=20`
- **Response `200 OK`:** `{"items": [User + conversation_count], "total": 12, "page": 1, "page_size": 20, "total_pages": 1}`

### 4.3. Cập nhật User (Đổi quyền / Khóa tài khoản / Sửa tên) — `PATCH /api/admin/users/{user_id}`
- **Request Body:** *(chỉ gửi các trường cần sửa)*
  ```json
  {
    "role": "student",
    "is_active": false,
    "full_name": "Nguyễn Văn An (Đã cập nhật)",
    "student_code": "A45123"
  }
  ```
- **Bảo vệ an toàn:** Admin không thể tự khóa hoặc tự hạ quyền của chính mình (`400`).

### 4.4. Xóa User — `DELETE /api/admin/users/{user_id}`
- Xóa tài khoản và toàn bộ hội thoại/tin nhắn của user đó (`ON DELETE CASCADE`). Không cho phép tự xóa chính mình (`400`).

### 4.5. Quản trị Lịch sử Hội thoại toàn hệ thống
- `GET /api/admin/conversations?user_id=&q=&from_date=&to_date=&page=1&page_size=20` — Trả danh sách hội thoại kèm `user_email`, `user_full_name`, `user_student_code`, `user`, `message_count`, `last_message_preview`; hỗ trợ tìm kiếm theo tiêu đề, nội dung tin nhắn, tên/email/mã SV và lọc theo khoảng thời gian.
- `GET /api/admin/conversations/{conversation_id}/messages` — Xem toàn bộ tin nhắn theo thứ tự thời gian (`cũ → mới`) kèm `citations` và `filters`.
- `PATCH /api/admin/conversations/{conversation_id}` — Đổi tiêu đề hội thoại bất kỳ (`{"title": "..."}`).
- `DELETE /api/admin/conversations/{conversation_id}` — Xóa hội thoại vi phạm/rác.

---

## 5. Endpoints Tương thích ngược (Không cần đăng nhập — Internal / Health / Raw Retrieval)

- `GET /health` — Kiểm tra trạng thái Qdrant (`points_count: 7322`), model BGE-M3 local, SQLite WAL và Vertex AI.
- `GET /stats` — Cấu hình chi tiết vector Dense (1024d) + Sparse (IDF) và payload schema trên Qdrant.
- `POST /search` — Truy vấn trực tiếp top-k chunks + `parent_text` từ Qdrant (0 LLM).

---

## 6. Kích hoạt Google Cloud Vertex AI thật khi có Key

Backend đã nối sẵn `google-genai` (`vertexai=True`). Khi có thông tin xác thực GCP:

1. **Dùng Service Account JSON:**
   - Copy file JSON vào `./secrets/gcp-sa.json` (thư mục `secrets/` đã được `.gitignore` và mount read-only vào `/secrets`).
   - Cập nhật `.env`:
     ```env
     VERTEX_PROJECT_ID=your-gcp-project-id
     VERTEX_LOCATION=asia-southeast1
     VERTEX_MODEL=gemini-2.5-flash
     GOOGLE_APPLICATION_CREDENTIALS=/secrets/gcp-sa.json
     ```
2. **Hoặc dùng Vertex AI Express API Key:**
   - Cập nhật `.env`:
     ```env
     VERTEX_API_KEY=your-vertex-express-api-key
     VERTEX_MODEL=gemini-2.5-flash
     ```
3. Khởi động lại container API (không ảnh hưởng dữ liệu Qdrant hay SQLite):
   ```bash
   docker compose up -d rag-api
   ```
   Kiểm tra `GET /api/admin/overview` hoặc `GET /health` sẽ thấy `vertex_ai: "configured"` và `/api/chat` chuyển sang `mode: "vertex_ai"`.
