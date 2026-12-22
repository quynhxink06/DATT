# ĐẶC TẢ THIẾT KẾ UX/UI (DESIGN SPECIFICATION)
## Ứng dụng Web: Trợ lý Tư vấn Học vụ AI & Cổng Quản trị RAG — Trường Đại học Thăng Long

- **Phiên bản:** `1.0.0` (Ready-for-Dev Handoff)
- **Tệp Design Tokens đi kèm:** `./tokens.css`
- **Đối tượng sử dụng:** Sinh viên / Học viên ĐH Thăng Long (`role: "student"`) & Quản trị viên học vụ / Hệ thống (`role: "admin"`)
- **Dải thiết bị hỗ trợ:** Mobile `375px` → Tablet `768px` → Laptop `1024px` → Desktop `1440px+`
- **Chế độ hiển thị:** Light Mode (mặc định học thuật) & Dark Mode (đồng bộ class `.dark` hoặc `data-theme="dark"`)

---

## 1. Triết lý Thiết kế & Nhận diện Học thuật (Design Direction)

### 1.1. Định hướng thẩm mỹ & Trải nghiệm
1. **Học thuật hiện đại & Tin cậy (Modern Academic Trust):** Sinh viên tra cứu quy chế học phí, học bổng, điều kiện tốt nghiệp cần cảm giác **chính thống, minh bạch, có căn cứ pháp lý rõ ràng** chứ không phải một chatbot tán gẫu mơ hồ. Mọi câu trả lời đều đặt **nguồn trích dẫn văn bản gốc** làm trọng tâm kiểm chứng.
2. **Tối ưu đọc văn bản tiếng Việt dài (Vietnamese Long-form Readability):**
   - Sử dụng cặp font **`Be Vietnam Pro`** (ưu tiên số 1 vì dấu tiếng Việt cân đối, x-height thoáng) kết hợp fallback **`Inter`** và **`JetBrains Mono`** cho mã sinh viên (`A45128`), mã học phần, điểm `score` và số hiệu văn bản.
   - Cỡ chữ nội dung tư vấn chuẩn `15px` (`--text-base: 0.9375rem`), giãn dòng `1.72` (`--leading-relaxed`), độ rộng dòng đọc tối đa `72–78 ký tự` (`--chat-column-max: 820px`) giúp đọc bảng biểu học phí và các khoản/điều quy chế dài không mỏi mắt.
3. **Bảng màu cảm hứng Đại học Thăng Long (Tiết chế & Chuyên nghiệp):**
   - **Nền chủ đạo:** Trung tính sáng `Slate/Zinc` (`#F8FAFC` / `#FFFFFF` ở Light; `#0B0F17` / `#111827` ở Dark) giữ không gian thoáng sạch tới 85% diện tích màn hình.
   - **Điểm nhấn thương hiệu (TLU Burgundy / Crimson):** `#9F1239` (Light) / `#E11D48` (Dark) chỉ dùng có chủ đích cho nút CTA chính, bong bóng câu hỏi của sinh viên, chỉ mục số trích dẫn `[1]` và trạng thái đang chọn.
   - **Điểm nhấn tri thức (Academic Navy):** `#284FB5` (Light) / `#7DA2FF` (Dark) dành riêng cho liên kết văn bản nguồn, badge Năm học áp dụng và viền hover của `CitationCard`, giúp tách bạch rõ *"hành động giao diện"* (Đỏ Burgundy) với *"tài liệu học vụ"* (Xanh Navy).

### 1.2. Quy ước Ánh xạ `tokens.css` vào React / Vite / Tailwind CSS
Kỹ sư Frontend chỉ cần import `design/tokens.css` vào `src/index.css` và dùng trực tiếp biến CSS hoặc ánh xạ vào Tailwind:

| Nhóm | Biến CSS (`tokens.css`) | Mục đích sử dụng chuẩn trên UI |
| :--- | :--- | :--- |
| **Nền ứng dụng** | `var(--bg-app)` / `var(--bg-surface)` | Nền trang chính, khung luồng chat / Thẻ trắng, bảng dữ liệu, bong bóng AI |
| **Nền phụ & Active** | `var(--bg-surface-subtle)` / `var(--bg-surface-active)` | Sidebar lịch sử, `thead` bảng Admin / Hội thoại đang mở, tab Admin active |
| **Văn bản** | `var(--text-primary)` / `var(--text-secondary)` / `var(--text-tertiary)` | Nội dung chính / Đoạn trích `snippet`, phụ đề / Timestamp, placeholder |
| **Thương hiệu** | `var(--brand-primary)` / `var(--brand-primary-soft)` | Nút Gửi, nút Đăng nhập, bong bóng User / Nền chip bộ lọc đang kích hoạt |
| **Trích dẫn nguồn** | `var(--citation-bg)` / `var(--citation-border-hover)` | Nền thẻ `CitationCard` / Viền xanh Navy khi di chuột hoặc bấm từ inline `[1]` |
| **Trạng thái** | `var(--status-success-*)` / `warning-*` / `danger-*` | Badge Active & Qdrant Ready / Banner Mock Vertex AI & Văn bản cũ / Xóa & Lỗi |
| **Typography RAG** | Class `.tlu-prose` & `.tlu-tabular-nums` | Gắn trực tiếp vào container render Markdown câu trả lời AI & cột số bảng Admin |

---

## 2. Kiến trúc Thông tin, Routing & Phân quyền (IA & Routing)

### 2.1. Bảng Định tuyến (Route Map)

| Route Path | Tên màn hình | Quyền truy cập | API kết nối chính | Hành vi Điều hướng & Guard |
| :--- | :--- | :--- | :--- | :--- |
| `/login` | Đăng nhập | Public | `POST /api/auth/login`, `GET /api/auth/me` | Nếu đã đăng nhập: tự chuyển về `/` (hoặc URL `redirect` đã lưu trước đó). |
| `/register` | Đăng ký tài khoản | Public | `POST /api/auth/register` | Đăng ký thành công: tự đăng nhập (nếu API trả token) hoặc chuyển `/login` kèm toast xanh & điền sẵn email. |
| `/` | Tư vấn Học vụ AI (Hội thoại mới) | `student`, `admin` | `GET /api/conversations`, `POST /api/chat` | Chưa đăng nhập → chuyển `/login`. Gửi câu đầu tiên tự tạo/nhận `conversation_id` và cập nhật URL sang `/?c={id}` (hoặc `/c/{id}`). |
| `/?c={id}` *(hoặc `/c/{id}`)* | Chi tiết Hội thoại Tư vấn | `student`, `admin` | `GET /api/conversations/{id}/messages`, `PATCH/DELETE /api/conversations/{id}` | Tải lịch sử tin nhắn & trích dẫn của cuộc trò chuyện. Nếu `404` → toast thông báo & đưa về `/`. |
| `/admin` | Admin — Tổng quan Hệ thống | Chỉ `admin` | `GET /api/admin/overview` | Nếu `role === "student"` → hiển thị màn `403 Không có quyền truy cập` kèm nút quay lại `/`. |
| `/admin/users` | Admin — Quản lý Người dùng | Chỉ `admin` | `GET /api/admin/users`, `PATCH /api/admin/users/{id}`, `DELETE /api/admin/users/{id}` | Kiểm tra `currentUser.id === targetUser.id` để khóa cứng các nút tự xóa/tự khóa/tự hạ quyền. |
| `/admin/conversations` | Admin — Quản lý Cuộc trò chuyện | Chỉ `admin` | `GET /api/admin/conversations`, `GET /api/admin/conversations/{id}/messages`, `DELETE /api/admin/conversations/{id}` | Bấm vào 1 dòng mở Slide-over Drawer `540px` xem toàn bộ hội thoại & `citations` mà không mất trạng thái bộ lọc bảng. |

### 2.2. Sơ đồ Luồng Người dùng (User Flow)

```mermaid
flowchart LR
    Guest["Khách truy cập"] --> Login["/login Đăng nhập"]
    Guest --> Register["/register Đăng ký SV"]
    Register --> Login
    Login --> AuthMe["GET /api/auth/me"]
    AuthMe -->|"role: student"| Chat["/ Không gian Chat RAG"]
    AuthMe -->|"role: admin"| Chat
    Chat -->|"Nút Quản trị hệ thống (chỉ Admin)"| AdminOverview["/admin Tổng quan KPI"]
    AdminOverview --> AdminUsers["/admin/users Quản lý User"]
    AdminOverview --> AdminConvs["/admin/conversations Quản lý Hội thoại"]
    AdminConvs -->|"Click dòng"| ConvDrawer["Drawer xem chi tiết Messages + Citations"]
    AdminOverview -->|"Quay lại Chat"| Chat
```

---

## 3. Đặc tả Chi tiết Từng Màn hình & Wireframe (Desktop & Mobile)

### 3.1. Màn hình 1: Đăng nhập (`/login`) & Đăng ký (`/register`)

#### A. Bố cục Desktop (`>= 1024px`, chuẩn `1440x900`)
Chia 2 cột cân đối, chiều cao `100dvh`:
- **Cột trái (44% chiều rộng, nền gradient Burgundy trầm `#4C0519 → #881337`, chữ trắng):**
  - Logo / Huy hiệu chữ **ĐẠI HỌC THĂNG LONG — TRỢ LÝ HỌC VỤ AI** ở góc trên trái (`padding: 40px`).
  - Tiêu đề giới thiệu: *"Tra cứu quy chế, học phí, học bổng và tốt nghiệp chính xác từ văn bản gốc."*
  - 3 gạch đầu dòng giá trị thực tế:
    1. `1.486+` thông báo & quy chế chính thức từ `thanglong.edu.vn`.
    2. Trích dẫn trực tiếp tới từng **Chương, Điều, Khoản** và tệp đính kèm gốc.
    3. Lọc thông minh theo **Khóa (`K35`–`K39`)** và **Năm học áp dụng** để tránh nhầm văn bản hết hiệu lực.
  - Chân cột trái: Nút chuyển giao diện Sáng/Tối & dòng chú thích *"Hệ thống hỗ trợ sinh viên & phòng ban học vụ ĐH Thăng Long"*.
- **Cột phải (56% chiều rộng, nền `var(--bg-app)`, căn giữa thẻ Form `max-width: 440px`, `padding: 32px`, `border-radius: 14px`, `background: var(--bg-surface)`, `border: 1px solid var(--border-default)`, `shadow: var(--shadow-md)`):**

```text
+-----------------------------------------------------------------------------------+
|  [ĐẠI HỌC THĂNG LONG]                   |                                         |
|                                         |       +-------------------------+       |
|  Trợ lý Tư vấn Học vụ AI                |       |  Đăng nhập hệ thống     |       |
|  Tra cứu quy chế & thông báo chính      |       |  Dành cho SV & Cán bộ   |       |
|  thức kèm trích dẫn nguồn minh bạch.    |       |                         |       |
|                                         |       |  Email                  |       |
|  [✓] 1.486+ văn bản chính thống         |       |  [a45128@thanglong... ] |       |
|  [✓] Lọc đúng Khóa & Năm học áp dụng    |       |                         |       |
|  [✓] Đối chiếu trực tiếp file PDF/DOCX  |       |  Mật khẩu          [👁] |       |
|                                         |       |  [••••••••••••••••••••] |       |
|                                         |       |                         |       |
|                                         |       |  [   Đăng nhập   (CTA)] |       |
|                                         |       |                         |       |
|  © Trường Đại học Thăng Long            |       |  Chưa có tài khoản?     |       |
|                                         |       |  -> Đăng ký sinh viên   |       |
+-----------------------------------------------------------------------------------+
```

#### B. Bố cục Mobile (`375px – 767px`)
- Ẩn cột giới thiệu dài bên trái; thay bằng **Header gọn `64px`** phía trên thẻ Form gồm: Huy hiệu **TLU Học vụ AI** + Nút đổi Sáng/Tối.
- Thẻ Form chiếm `100%` chiều ngang (`padding: 20px 16px`), toàn bộ ô `<input>` bắt buộc dùng `font-size: 16px` (`--text-md`) và `height: 44px` để **không bị iOS Safari tự động phóng to màn hình** khi chạm gõ.

#### C. Chi tiết Trường dữ liệu & Validation (`/login` & `/register`)

| Màn hình | Trường (Field `name`) | Nhãn Tiếng Việt | Placeholder mẫu | Quy tắc Kiểm tra (Client + API) |
| :--- | :--- | :--- | :--- | :--- |
| `/login` | `email` | Email tài khoản | `a45128@thanglong.edu.vn` | Bắt buộc, đúng định dạng email, `autocomplete="email"`. |
| `/login` | `password` | Mật khẩu | `Nhập mật khẩu của bạn` | Bắt buộc, có nút ẩn/hiện mật khẩu (`aria-label="Hiện mật khẩu"`). |
| `/register` | `full_name` | Họ và tên | `Nguyễn Minh Anh` | Bắt buộc, tối thiểu 2 ký tự, tự `trim()` khoảng trắng thừa. |
| `/register` | `student_code` | Mã sinh viên *(khuyến nghị)* | `VD: A45128 (có thể để trống nếu là học viên mới)` | Tùy chọn hoặc theo schema BE (`string \| null`), tự viết hoa chữ cái đầu (`a45128` → `A45128`), gợi ý nhỏ dưới ô: *"Giúp hệ thống gợi ý nhanh khóa học của bạn"*. |
| `/register` | `email` | Email đăng nhập | `a45128@thanglong.edu.vn` | Bắt buộc, định dạng email hợp lệ. Nếu trùng (`400/409`) báo ngay dưới ô: *"Email này đã được đăng ký"*. |
| `/register` | `password` | Mật khẩu | `Tối thiểu 8 ký tự` | Bắt buộc, `>= 8` ký tự, có thanh báo độ mạnh 3 mức đơn giản. |
| `/register` | `confirm_password` | Xác nhận mật khẩu | `Nhập lại mật khẩu` | Chỉ kiểm tra ở FE: khớp 100% với `password` trước khi gọi `POST /api/auth/register`. |

---

### 3.2. Màn hình 2: Không gian Chat Tư vấn Học vụ RAG (`/` & `/?c={id}`)

#### A. Bố cục Tổng thể Desktop (`1440x900`)

```text
+-----------------------+-------------------------------------------------------------------+
| SIDEBAR (280px cố định)| TOPBAR (56px): Tiêu đề hội thoại          [Badge Nguồn] [Theme]   |
|-----------------------+-------------------------------------------------------------------|
| [TLU] Học vụ AI   [<] | THANH BỘ LỌC HỌC VỤ (48px sticky):                                |
|                       | [Chủ đề: Học phí v] [Năm học: 2026-2027 v] [Khóa: K38 v] [Từ 2024]|
| [+ Cuộc trò chuyện mới]| -> Đang lọc: Học phí · 2026-2027 · K38                [Xóa lọc]  |
| [🔍 Tìm lịch sử...   ] |-------------------------------------------------------------------|
|                       | [BANNER CHẾ ĐỘ MOCK - chỉ hiện khi response.mode === "mock"]      |
| HÔM NAY               |-------------------------------------------------------------------|
| > Học phí K38 kỳ 1... |              LUỒNG HỘI THOẠI (max-width: 820px căn giữa)          |
|   Điều kiện xét tốt...|                                                                   |
|                       |                              +----------------------------------+ |
| 7 NGÀY QUA            |                              | Quy định miễn giảm học phí K38   | |
|   Lịch thi lại học kỳ |                              | năm học 2026-2027 như thế nào?   | |
|   Học bổng khuyến...  |                              +----------------------------------+ |
|                       |                                                                   |
|                       |  [TLU AI] Trợ lý Học vụ                                           |
|                       |  +--------------------------------------------------------------+ |
|                       |  | Theo quy định học phí hiện hành áp dụng cho khóa **K38** [1]:| |
|                       |  | - Sinh viên thuộc diện chính sách nộp hồ sơ trước 15/10...   | |
|                       |  | | Đối tượng | Mức miễn giảm | Hồ sơ cần nộp |                | |
|                       |  | |---|---|---| ...                                            | |
|-----------------------|  +--------------------------------------------------------------+ |
| [Chỉ hiện với Admin:] |  NGUỒN VĂN BẢN ĐỐI CHIẾU (2 tài liệu):                            |
| [⚙ Quản trị hệ thống] |  +-----------------------------+ +-----------------------------+  |
|-----------------------|  | [1] Thông báo mức thu và    | | [2] Quy chế miễn giảm học   |  |
| (MA) Nguyễn Minh Anh  |  | miễn giảm học phí 2026-2027 | | phí hệ ĐH chính quy         |  |
|      SV · A45128  [⋯] |  | [2026-2027] [2026] [92%]    | | [2025-2026] [Điều 4 > K.2]  |  |
+-----------------------+  | "Sinh viên nộp đơn tại..."  | | "Hồ sơ xác nhận gồm..."     |  |
                           | [📄 Mở tệp gốc] [🔗 Bài đăng]| | [📄 Mở tệp gốc] [🔗 Bài đăng]|  |
                           +-----------------------------+ +-----------------------------+  |
                           -----------------------------------------------------------------|
                           | KHUNG NHẬP CHAT (max-width: 820px):                            |
                           | [Đang áp dụng lọc: Học phí · 2026-2027 · K38 ×]                |
                           | [ Nhập câu hỏi học vụ của bạn...                       ] [Gửi] |
                           | Trợ lý AI trích xuất từ văn bản thanglong.edu.vn. Hãy kiểm tra |
                           | tệp gốc trước khi nộp hồ sơ chính thức.                        |
                           +----------------------------------------------------------------+
```

#### B. Bố cục Mobile (`375px x 812px`)
- **Sidebar Lịch sử:** Chuyển thành **Slide-over Drawer bên trái** (`width: 85vw`, `max-width: 310px`, `z-index: var(--z-drawer)`) kèm lớp phủ mờ `var(--bg-overlay)`. Mở bằng nút Hamburger `[☰]` ở góc trái Topbar (`44x44px` touch target).
- **Topbar Mobile (`52px`):** `[☰]` | Tiêu đề rút gọn `1 dòng ellipsis` | Nút `[Bộ lọc (2)]` (hiện số lượng bộ lọc đang bật) + Nút `[+] Chat mới`.
- **Bộ lọc trên Mobile:** Để không chiếm mất màn hình đọc chat trên điện thoại `375px`, mặc định hiển thị 1 dải ngang cuộn mượt (`overflow-x: auto`, ẩn scrollbar) chứa các chip đang bật hoặc nút **`[⚙ Bộ lọc học vụ (Đang bật: 2)]`**. Khi sinh viên chạm vào, mở **Bottom Sheet cao tối đa `75dvh`** cho phép chọn Chủ đề, Năm học, Khóa, Năm văn bản cực dễ bằng ngón cái rồi bấm **"Áp dụng bộ lọc"**.
- **Danh sách `CitationCard` trên Mobile:** Chuyển từ lưới 2 cột (Desktop) sang **1 cột xếp dọc** hoặc dải thẻ vuốt ngang (`snap-x`), các nút `[📄 Mở tệp gốc]` và `[🔗 Bài đăng]` cao tối thiểu `36px` để bấm không trượt.
- **Bảng biểu Markdown trong câu trả lời AI:** Bọc trong `<div class="overflow-x-auto -mx-1 px-1">` để bảng học phí/lịch học nhiều cột cuộn ngang mượt bên trong bong bóng AI mà không làm vỡ khung trang `375px`.

#### C. Phân cấp Component (Component Hierarchy — Màn Chat)
- `ChatPageLayout`
  - `ConversationSidebar` (Desktop cố định `280px` có nút thu gọn, Mobile Drawer)
    - `NewChatButton` (reset `conversation_id = null`, giữ hoặc cho phép reset bộ lọc)
    - `SidebarSearchInput` (lọc nhanh danh sách `conversations` tại client theo `title`)
    - `ConversationGroupList` (nhóm *Hôm nay*, *7 ngày qua*, *30 ngày qua*, *Cũ hơn*)
      - `ConversationItem` (hover/menu `[⋯]` có **Đổi tên** `PATCH /api/conversations/{id}` & **Xóa** `DELETE /api/conversations/{id}`)
    - `SidebarUserFooter` (`full_name`, badge `student_code` hoặc badge `ADMIN`, nút chuyển sang `/admin` nếu `user.role === "admin"`, nút đổi Theme, nút Đăng xuất)
  - `ChatWorkspace`
    - `ChatTopbar`
    - `AcademicFilterBar` *(xem đặc tả chi tiết Mục 4.1)*
    - `MockVertexBanner` *(chỉ hiển thị khi phản hồi có `mode === "mock"` hoặc cờ hệ thống báo mock)*
    - `MessageViewport`
      - `WelcomeEmptyState` *(khi chưa có tin nhắn — kèm 6 gợi ý câu hỏi thật ở Mục 5.1)*
      - `MessageTurnList`
        - `UserMessageBubble` (căn phải, nền `var(--bg-bubble-user)`, bo góc `16px 16px 4px 16px`, max-width `78%`)
        - `AssistantMessageBlock` (căn trái, rộng tối đa `100%` của cột `820px`)
          - `MarkdownAnswerRenderer` (class `.tlu-prose`, biến `[1]`, `[2]` nếu có thành nút neo cuộn xuống & highlight thẻ trích dẫn tương ứng, kèm nút `Sao chép câu trả lời`)
          - `CitationSection` *(xem đặc tả chi tiết Mục 4.2)*
        - `RagRetrievalProgressIndicator` *(hiển thị khi đang chờ `POST /api/chat`)*
    - `ChatComposer` (ô nhập liệu + chip nhắc bộ lọc hiện hành + phím tắt)

---

### 3.3. Màn hình 3: Cổng Quản trị Hệ thống Admin (`/admin`, `/admin/users`, `/admin/conversations`)

#### A. Khung Bố cục Chung `AdminShell` (Desktop `1440px` & Mobile `375px`)
- **Admin Sidebar trái (`248px` trên Desktop, Drawer trên Mobile `< 1024px`):**
  - Header thương hiệu: **TLU RAG ADMIN** + nhãn phụ `Quản trị Học vụ`.
  - Menu điều hướng chính (3 mục rõ ràng, mục đang chọn có nền `var(--bg-surface-active)`, viền trái `3px solid var(--brand-primary)` và chữ `var(--text-brand)` đậm `600`):
    1. `📊 Tổng quan hệ thống` → `/admin`
    2. `👥 Quản lý người dùng` → `/admin/users`
    3. `💬 Quản lý cuộc trò chuyện` → `/admin/conversations`
  - Khu vực dưới đáy Sidebar:
    - Nút nổi bật viền mảnh: **`← Quay lại Chat Tư vấn`** (trở về `/` để Admin tự test hỏi đáp RAG ngay lập tức).
    - Khối tài khoản Admin hiện hành + Nút đổi giao diện Sáng/Tối + Đăng xuất.
- **Vùng nội dung chính (`max-width: 1280px`, `padding: 24px 32px` trên Desktop, `16px` trên Mobile).**

---

#### B. Trang 3.1: Tổng quan Hệ thống (`/admin` — `GET /api/admin/overview`)

```text
+------------------------+------------------------------------------------------------------+
| ADMIN SIDEBAR (248px)  | Tổng quan hệ thống                          [↻ Làm mới dữ liệu]  |
|------------------------| Giám sát hoạt động tư vấn học vụ, kho Qdrant & kết nối Vertex AI |
| [📊 Tổng quan] (Active)|------------------------------------------------------------------|
| [👥 Người dùng]        | [CẢNH BÁO CHẾ ĐỘ MOCK - nếu vertex_ai !== ready/configured]      |
| [💬 Cuộc trò chuyện]   |------------------------------------------------------------------|
|                        | +--------------------+ +--------------------+ +----------------+ |
|                        | | TỔNG NGƯỜI DÙNG    | | ĐANG HOẠT ĐỘNG     | | CUỘC TRÒ CHUYỆN| |
|                        | | 1,248              | | 1,215 (97.4%)      | | 4,892          | |
|                        | | Tài khoản đăng ký  | | is_active = true   | | Tổng phiên hỏi | |
|                        | +--------------------+ +--------------------+ +----------------+ |
|                        | +--------------------+ +--------------------+ +----------------+ |
|                        | | TỔNG TIN NHẮN      | | VECTOR QDRANT      | | VERTEX AI LLM  | |
|                        | | 19,430             | | 7,322 points       | | ● Đang chạy thử| |
|                        | | Trung bình ~4/phiên| | thanglong_hoc_vu   | | Mock Mode      | |
|------------------------| +--------------------+ +--------------------+ +----------------+ |
| [← Quay lại Chat RAG]  | +-----------------------------------+ +------------------------+ |
| (AD) Quản trị viên     | | Lối tắt nghiệp vụ Quản trị        | | Trạng thái Hạ tầng RAG | |
|      admin@thanglong.. | | -> Quản lý & phân quyền User      | | • Qdrant Hybrid RRF: OK| |
|                        | | -> Kiểm tra chất lượng hội thoại  | | • Vertex AI: Xem chi...| |
+------------------------+ +-----------------------------------+ +------------------------+ |
```

- **Đặc tả 6 Thẻ KPI (ánh xạ 1-1 từ `GET /api/admin/overview`):**
  - Lưới Responsive: `grid-cols-1 sm:grid-cols-2 xl:grid-cols-3`, `gap: 16px`.
  - Mỗi thẻ dùng `background: var(--bg-surface)`, `border: 1px solid var(--border-default)`, `border-radius: 14px`, `padding: 20px`, số liệu lớn dùng `font-size: 28px`, `font-weight: 700`, `.tlu-tabular-nums`:
    1. **Tổng người dùng (`users`):** Định dạng số có dấu phẩy hàng nghìn (`Intl.NumberFormat('vi-VN')`).
    2. **Tài khoản hoạt động (`active_users`):** Hiển thị số lượng kèm badge phần trăm `(active_users / users * 100)%` màu xanh lá.
    3. **Tổng cuộc trò chuyện (`conversations`):** Tổng số phiên tư vấn đã lưu.
    4. **Tổng lượt tin nhắn (`messages`):** Hiển thị thêm chỉ số phụ tự tính `Trung bình (messages / max(conversations, 1)).toFixed(1) tin/cuộc trò chuyện`.
    5. **Đoạn văn bản Qdrant (`qdrant_points`):** Số lượng vector chunks hiện có trong collection (nếu `0` → hiện cảnh báo màu cam *"Chưa nạp dữ liệu ingest"*).
    6. **Trạng thái Vertex AI (`vertex_ai`):**
       - Nếu đã cấu hình key / hoạt động thật (`configured` / `ready` / `online` / `active`): Badge xanh lá `● Đã kết nối Vertex AI`.
       - Nếu đang ở chế độ mock chưa gắn key (`mock` / `unconfigured` / `false`): Badge vàng hổ phách `● Chế độ Mock (Chưa gắn Key)` kèm dòng giải thích ngắn *"Truy xuất Qdrant hoạt động thật; câu trả lời đang tổng hợp bằng bộ mô phỏng."*

---

#### C. Trang 3.2: Quản lý Người dùng (`/admin/users` — `GET/PATCH/DELETE /api/admin/users`)

- **Thanh Công cụ Lọc & Tìm kiếm (Filter Toolbar):**
  - Ô tìm kiếm (`min-width: 280px`, debounce `300ms`): *"Tìm theo họ tên, email hoặc mã sinh viên (VD: A45128)..."*
  - Dropdown **Vai trò (`role`)**: `Tất cả vai trò` | `Sinh viên (student)` | `Quản trị viên (admin)`.
  - Dropdown **Trạng thái (`is_active`)**: `Tất cả trạng thái` | `Đang hoạt động` | `Đã khóa`.
  - Bộ đếm kết quả bên phải: *"Hiển thị 20 / 1.248 người dùng"*.
- **Cấu trúc Bảng Dữ liệu (Desktop `>= 768px`):**

| Cột | Độ rộng | Nội dung hiển thị | Quy tắc UX & Tương tác |
| :--- | :--- | :--- | :--- |
| **Người dùng** | `28%` | Avatar chữ cái đầu + `full_name` (đậm) + badge nhỏ **`Bạn`** nếu `row.id === currentUser.id`, dòng dưới là `email` (`--text-secondary`). | Text-truncate an toàn khi email dài. |
| **Mã SV** | `14%` | `student_code` hiển thị font `var(--font-mono)` (VD: `A45128`). Nếu trống hiển thị `—` mờ. | Giúp Admin phòng đào tạo đối chiếu nhanh hồ sơ sinh viên. |
| **Vai trò** | `16%` | Badge hoặc Select đổi nhanh: `Sinh viên` (viền xám trung tính) / `Quản trị viên` (nền `var(--brand-primary-soft)`, chữ đỏ Burgundy). | Đổi quyền gọi `PATCH /api/admin/users/{id}` (`{ role }`) sau bước xác nhận nhanh hoặc Popover confirm. |
| **Trạng thái** | `16%` | Badge có chấm tròn: `● Hoạt động` (xanh lá) hoặc `● Đã khóa` (đỏ). | Nhìn lướt phân biệt ngay tài khoản bị đình chỉ. |
| **Ngày tạo** | `12%` | `created_at` định dạng `dd/MM/yyyy` (`.tlu-tabular-nums`). | Hover xem giờ chi tiết `HH:mm dd/MM/yyyy`. |
| **Thao tác** | `14%` (căn phải) | Nút **Đổi quyền** · **Khóa / Mở khóa** · **Xóa** (icon thùng rác đỏ). | **QUY TẮC BẮT BUỘC (`isSelf`):** Khi `row.id === currentUser.id`, **vô hiệu hóa (`disabled`)** nút Xóa, nút Khóa và nút Hạ quyền xuống `student`, kèm tooltip: *"Không thể tự khóa, hạ quyền hoặc xóa tài khoản đang đăng nhập."* |

- **Hiển thị Mobile (`< 768px`):** Chuyển từng dòng bảng thành **User Card xếp dọc** gồm Header (Tên + Badge Vai trò + Badge Trạng thái), dòng Email & Mã SV, và hàng nút thao tác dưới chân thẻ.

---

#### D. Trang 3.3: Quản lý Cuộc trò chuyện (`/admin/conversations` & Drawer Chi tiết)

- **Thanh Công cụ Lọc:**
  - Ô tìm kiếm từ khóa tiêu đề cuộc trò chuyện / tên hoặc email sinh viên (debounce `300ms`).
  - Bộ lọc **Người dùng (`user_id`)**: Combobox chọn hoặc dán email / mã sinh viên để lọc riêng lịch sử hỏi đáp của 1 sinh viên cụ thể (hỗ trợ gắn query URL `/admin/conversations?user_id=123` để bấm nhảy sang trực tiếp từ bảng `/admin/users`!).
- **Bảng Danh sách Hội thoại:**
  1. **Tiêu đề cuộc trò chuyện (`title`):** Chữ đậm, tối đa 1 dòng ellipsis + ID rút gọn bên dưới.
  2. **Sinh viên / Người tạo:** `full_name` + badge `student_code` + `email`.
  3. **Số tin nhắn (`message_count` nếu có):** Badge số lượng `.tlu-tabular-nums`.
  4. **Cập nhật lần cuối (`updated_at` / `created_at`):** Định dạng tương đối thân thiện (*"10 phút trước"*, *"11/12/2026 09:15"*).
  5. **Thao tác:** Nút **`[👁 Xem chi tiết]`** và Nút **`[🗑 Xóa]`** (mở Modal xác nhận xóa).
- **Slide-over Drawer Xem Chi tiết Hội thoại (`width: 540px` trên Desktop, `100vw` full-screen sheet trên Mobile):**
  - Mở mượt từ cạnh phải khi bấm vào bất kỳ dòng nào hoặc nút `Xem chi tiết`, gọi `GET /api/admin/conversations/{id}/messages`.
  - **Header Drawer (cố định trên cùng):** Tiêu đề cuộc trò chuyện, thông tin sinh viên (`Nguyễn Minh Anh · A45128 · a45128@thanglong.edu.vn`), nút `[🗑 Xóa hội thoại]` và nút đóng `[✕]`.
  - **Body Drawer (cuộn độc lập):** Hiển thị toàn bộ luồng hỏi đáp ở chế độ **Read-only Audit**:
    - Tin nhắn sinh viên + thời gian gửi + các bộ lọc học vụ đã gửi kèm (nếu payload lưu).
    - Tin nhắn AI trả lời (render Markdown `.tlu-prose`) + badge chế độ sinh câu trả lời (`Vertex AI` hoặc `Mock Mode`) + danh sách **thẻ `CitationCard` thu gọn** (Admin bấm mở link gốc hoặc bung `snippet` để kiểm tra xem RAG trích dẫn đúng hay sai quy chế).

---

## 4. Đặc tả Chuyên sâu 2 Thành phần Cốt lõi: Bộ lọc Học vụ & Thẻ Trích dẫn Nguồn

### 4.1. Thanh Bộ lọc Học vụ Thông minh (`AcademicFilterBar`)

> **Vấn đề UX thực tế tại trường đại học:** Cùng một câu hỏi *"Điều kiện xét học bổng và mức học phí?"*, quy định của **Khóa K36** khác **Khóa K38**, và thông báo năm **2021** có thể đã hết hiệu lực vào năm học **2026–2027**. Bộ lọc phải giúp sinh viên khoanh vùng chính xác chỉ trong 1–2 cú chạm và luôn nhìn thấy rõ mình đang lọc trong phạm vi nào.

#### A. Ánh xạ Tham số API `POST /api/chat` & Danh mục Dữ liệu Thật của ĐH Thăng Long

| Nhãn UI hiển thị | Tham số gửi `POST /api/chat` | Kiểu UI Control | Giá trị Enum / Tùy chọn chuẩn từ kho RAG ĐH Thăng Long | Mặc định |
| :--- | :--- | :--- | :--- | :--- |
| **Chủ đề** | `topic_slug` (`string \| null`) | Dropdown có icon | • `null`: Tất cả chủ đề<br>• `hoc-vu`: Học vụ chung<br>• `quy-che-quy-dinh`: Quy chế & Quy định<br>• `dang-ky-hoc-va-lich-hoc`: Đăng ký học & Lịch học<br>• `hoc-phi`: Học phí & Miễn giảm<br>• `tot-nghiep`: Xét & Nhận bằng Tốt nghiệp<br>• `thi-va-danh-gia`: Thi & Đánh giá kết quả<br>• `hoc-bong`: Học bổng<br>• `tuyen-sinh-sau-dai-hoc`: Tuyển sinh & Sau đại học | `null` *(Tất cả chủ đề)* |
| **Năm học** | `academic_year` (`string \| null`) | Dropdown nổi bật | `null` (Mọi năm học), `2026-2027`, `2025-2026`, `2024-2025`, `2023-2024`, `2022-2023`, `2021-2022`, `2020-2021` | `null` |
| **Khóa / Hệ** | `cohort` (`string \| null`) | Dropdown nhóm 2 phần | **Khóa ĐH:** `K39`, `K38`, `K37`, `K36`, `K35`, `K34`, `K33`, `K32`<br>**Bậc đào tạo:** `dai_hoc_chinh_quy` (Đại học chính quy), `thac_si` (Thạc sĩ), `tien_si` (Tiến sĩ) | `null` |
| **Độ mới văn bản** | `min_year` / `year` (`number \| null`) | Quick Toggle / Segmented Popover | • **Mặc định:** Mọi năm (`year: null, min_year: null`)<br>• **Chip 1 chạm:** `Từ 2024 trở lại đây` → gửi `min_year: 2024`<br>• **Chọn năm cụ thể:** `2026`, `2025`, `2024`, `2023`, `2022`... → gửi `year: <năm>` *(khi chọn `year` cụ thể thì xóa `min_year` để không xung đột)* | `null` |

#### B. Hành vi UX Chống nhầm lẫn Văn bản cũ
1. **Dải Tóm tắt Phạm vi Đang lọc (Active Scope Pill):** Ngay khi có ít nhất 1 bộ lọc khác `null`, hiển thị dải chip màu đỏ Burgundy nhạt (`var(--brand-primary-soft)`) ở cả thanh Filter và ngay mép trên khung nhập chat:
   `Đang tra cứu trong: [Học phí ×] [Năm học 2026-2027 ×] [Khóa K38 ×]  —  Đặt lại tất cả`
2. **Gợi ý khóa tự động thông minh (Non-intrusive Suggestion):** Nếu sinh viên có `student_code` nhưng chưa bật bộ lọc nào, không tự ý khóa cứng bộ lọc ngầm (tránh bỏ sót quy chế chung toàn trường), mà hiển thị 1 chip gợi ý nhẹ nhàng 1 chạm: `+ Lọc văn bản gần đây (từ 2024)`.

---

### 4.2. Thẻ Trích dẫn Nguồn Tài liệu (`CitationCard`)

Mỗi câu trả lời từ `POST /api/chat` trả về mảng `citations`. Khu vực này đặt ngay bên dưới khối văn bản Markdown của AI với tiêu đề phụ: **`NGUỒN VĂN BẢN ĐỐI CHIẾU ({citations.length})`**.

#### A. Wireframe Giải phẫu `CitationCard`

```text
+--------------------------------------------------------------------------------+
| [1]  Thông báo V/v mức thu học phí và chính sách miễn giảm HK1     [Độ khớp cao]|
|      📍 Chương II > Điều 5 > Khoản 2: Hồ sơ miễn giảm học phí        (0.89)    |
|                                                                                |
|      [📅 Năm học: 2026-2027]   [🗓 Năm VB: 2026]                               |
|                                                                                |
|      "Sinh viên thuộc diện miễn, giảm học phí nộp hồ sơ xác nhận tại Phòng     |
|       Công tác Sinh viên trước ngày 15/10 hằng năm kèm bản sao công chứng..."  |
|       [Xem thêm đoạn trích v]                                                  |
|--------------------------------------------------------------------------------|
|  [📄 Mở tệp văn bản gốc ↗]              [🔗 Xem bài thông báo thanglong.edu.vn]|
+--------------------------------------------------------------------------------+
```

#### B. Quy tắc Hiển thị Từng Trường Payload `citations[]` (Kèm Xử lý Edge-case Thực tế)

| Trường API | Vị trí & Phong cách hiển thị | Xử lý Dữ liệu Khuyết / Quy tắc Nghiệp vụ Quan trọng |
| :--- | :--- | :--- |
| **Số thứ tự `[index + 1]`** | Ô vuông bo góc `22x22px`, nền `var(--citation-index-bg)` (`#9F1239`), chữ trắng đậm `12px`. | Khi sinh viên bấm số `[1]` trong đoạn trả lời Markdown, cuộn mượt tới thẻ `[1]` và nháy viền xanh Navy `1.5s`. |
| `title` | Tiêu đề chính của thẻ (`font-size: 14px`, `font-weight: 600`, tối đa 2 dòng). | **LƯU Ý THỰC TẾ DỮ LIỆU:** Một số chunk trong kho Qdrant có `title: null` nhưng có `heading_path`. Quy tắc fallback bắt buộc ở FE: `displayTitle = citation.title \|\| citation.heading_path?.split(">")[0]?.trim() \|\| "Văn bản học vụ (" + citation.doc_id + ")"`. |
| `heading_path` | Dòng định vị điều khoản màu `var(--text-secondary)` (`12.5px`) với icon mục lục `📍`. | Nếu `heading_path` trùng hệt `displayTitle` thì ẩn dòng lặp này để thẻ gọn sạch; nếu có phân cấp (`Chương > Điều > Khoản`) thì giữ nguyên để sinh viên tra đúng dòng. |
| `academic_year` & `year` | Cụm Badge thời hiệu ngay dưới tiêu đề: `academic_year` dùng nền xanh Navy nhạt (`var(--status-info-bg)`), `year` dùng badge trung tính. | **Cảnh báo văn bản cũ tự động:** Nếu `Number(citation.year) <= 2022` (cũ hơn 3–4 năm so với hiện tại), đổi badge năm sang màu vàng cảnh báo (`var(--status-warning-bg)`) kèm nhãn `⚠ Văn bản năm {year} — lưu ý kiểm tra hiệu lực`. |
| `score` | Góc trên bên phải thẻ. | Vì RRF score hoặc Cosine score có thang điểm khác nhau (RRF thường `0.015–0.04`, Cosine/rerank `0.65–0.99`), hiển thị thông minh:<br>• Nếu `score <= 0.1` (thang RRF): Hiển thị badge `Hạng #{index + 1}` và tooltip `Điểm RRF: {score.toFixed(4)}`.<br>• Nếu `score > 0.1` (thang chuẩn hóa `0..1`): Hiển thị `%` (`Math.round(score * 100)%`) với nhãn màu xanh khi `>= 75%`. |
| `snippet` | Khối trích dẫn nguyên văn (`font-size: 13px`, chữ nghiêng nhẹ hoặc viền trái `2px solid var(--border-strong)`, nền `var(--bg-surface-subtle)`). | Mặc định kẹp `line-clamp-2` (`2 dòng`). Có nút `Xem thêm` / `Thu gọn` để bung toàn bộ đoạn văn bản gốc ngay tại chỗ. |
| `target_url` | Nút hành động chính bên trái chân thẻ: **`📄 Mở tệp gốc ↗`**. | Mở tab mới (`target="_blank" rel="noopener noreferrer"`). Thường dẫn tới file PDF/DOCX Google Drive hoặc tệp đính kèm. Nếu `target_url` rỗng hoặc trùng `source_page_url` thì chỉ hiện 1 nút duy nhất để không dư thừa. |
| `source_page_url` | Nút phụ bên phải chân thẻ: **`🔗 Bài đăng gốc ↗`**. | Mở bài thông báo chính thức trên cổng `thanglong.edu.vn/vi/...`. Nếu thiếu thì ẩn nút này. |

---

## 5. Ma trận Đầy đủ các Trạng thái Giao diện (UI States Specification)

### 5.1. Trạng thái Rỗng (Empty States)

#### A. Empty State Màn hình Chat Mới (`WelcomeEmptyState`)
Hiển thị căn giữa vùng chat khi `messages.length === 0`:
- Huy hiệu tròn đỏ Burgundy mềm (`48x48px`) + lời chào cá nhân hóa:
  - Tiêu đề (`24px`, `font-weight: 700`): **"Xin chào {firstName}, tôi có thể hỗ trợ học vụ gì cho bạn?"**
  - Mô tả phụ (`14px`, `var(--text-secondary)`): *"Tra cứu quy chế đào tạo, học phí, học bổng, đăng ký tín chỉ và xét tốt nghiệp từ kho văn bản chính thức của Trường Đại học Thăng Long."*
- **Lưới 6 Câu hỏi Học vụ Gợi ý Thực tế của ĐH Thăng Long (`grid-cols-1 md:grid-cols-2`, `gap: 12px`):**
  *(Khi sinh viên bấm vào 1 thẻ gợi ý: tự động điền câu hỏi và gợi ý bật `topic_slug` tương ứng hoặc gửi ngay lập tức)*

| # | Nhãn Chủ đề trên thẻ | Nội dung câu hỏi gợi ý thực tế | `topic_slug` gắn kèm |
| :-: | :--- | :--- | :--- |
| 1 | 💰 Học phí & Miễn giảm | *"Quy định mức thu học phí và hồ sơ xét miễn giảm học phí hệ đại học chính quy năm học mới nhất?"* | `hoc-phi` |
| 2 | 🎓 Xét Tốt nghiệp | *"Điều kiện xét tốt nghiệp đại học chính quy và thủ tục đăng ký nhận bằng tốt nghiệp gồm những gì?"* | `tot-nghiep` |
| 3 | 📅 Đăng ký học & Lịch học | *"Quy định về đăng ký học phần, rút bớt học phần và xử lý khi trùng lịch học tại trường?"* | `dang-ky-hoc-va-lich-hoc` |
| 4 | 🏆 Học bổng | *"Tiêu chuẩn điểm trung bình học tập và điểm rèn luyện để xét học bổng khuyến khích học tập?"* | `hoc-bong` |
| 5 | 📝 Thi & Đánh giá | *"Quy định về điều kiện dự thi kết thúc học phần, vắng thi có lý do và phúc khảo bài thi?"* | `thi-va-danh-gia` |
| 6 | 📘 Quy chế Đào tạo | *"Quy định về cảnh báo học vụ, bảo lưu kết quả học tập và thời gian đào tạo tối đa theo tín chỉ?"* | `quy-che-quy-dinh` |

#### B. Các Empty State Khác trên Toàn Hệ thống

| Vị trí | Tiêu đề Empty State | Mô tả hướng dẫn | Hành động (CTA) |
| :--- | :--- | :--- | :--- |
| **Sidebar Lịch sử trống** | `Chưa có cuộc trò chuyện nào` | *"Các câu hỏi tư vấn học vụ của bạn sẽ tự động lưu tại đây để tra cứu lại."* | Không cần nút phụ (đã có nút `+ Cuộc trò chuyện mới` ngay phía trên). |
| **RAG không có `citations` khớp bộ lọc** | `Không tìm thấy văn bản khớp bộ lọc hiện tại` | AI trả lời lịch sự kèm hộp gợi ý: *"Bộ lọc hiện tại (VD: Khóa / Năm học) có thể quá hẹp so với văn bản chung toàn trường."* | Nút **`[Thử tìm lại không giới hạn bộ lọc]`** (reset filter & gửi lại câu hỏi trong 1 cú bấm). |
| **Bảng Admin `/admin/users` hoặc `/admin/conversations` rỗng khi lọc** | `Không tìm thấy kết quả phù hợp` | *"Không có bản ghi nào khớp với từ khóa hoặc điều kiện lọc bạn đang chọn."* | Nút **`[Xóa bộ lọc tìm kiếm]`**. |

---

### 5.2. Trạng thái Đang tải & Tiến trình Truy xuất RAG (Loading & Skeleton)

1. **Tiến trình Đang trả lời `POST /api/chat` (2 Pha minh bạch):**
   - Ngay khi bấm **Gửi**: Tin nhắn của sinh viên xuất hiện tức thì ở cột phải (Optimistic UI), khóa nút Gửi để chống double-submit.
   - Bên dưới xuất hiện khối `RagRetrievalProgressIndicator`:
     - **Pha 1 (`0ms – 1.200ms`):** Chấm tròn nhấp nháy + *"Đang truy xuất văn bản học vụ từ kho Qdrant..."* (nếu có bộ lọc, ghi rõ: *"theo chủ đề Học phí · K38"*).
     - **Pha 2 (`> 1.200ms` cho tới khi xong):** *"Đang đối chiếu điều khoản & tổng hợp câu trả lời..."* kèm 3 dòng khung xương (shimmer skeleton) mô phỏng đoạn văn bản và 2 khung thẻ trích dẫn mờ.
2. **Skeleton khi chuyển cuộc trò chuyện (`GET /api/conversations/{id}/messages`):** 3 khối shimmer xen kẽ phải – trái – phải trong `200ms+` (tránh giật màn hình nếu phản hồi nhanh `< 150ms`).
3. **Skeleton trang Admin (`/admin`, `/admin/users`, `/admin/conversations`):**
   - 6 ô KPI hiển thị khung shimmer đúng chiều cao `116px`.
   - Bảng dữ liệu hiển thị `6 dòng` shimmer giữ nguyên tiêu đề cột `<thead>`, khi đổi bộ lọc thì làm mờ nhẹ thân bảng (`opacity: 0.55`) thay vì xóa trắng gây chớp mắt.

---

### 5.3. Banner Chế độ Chạy thử Vertex AI (`MockVertexBanner`)

Khi hệ thống chưa gắn khóa Vertex AI (nhận biết qua cờ `mode === "mock"` trong phản hồi `POST /api/chat` hoặc `vertex_ai` ở trạng thái `mock` / chưa cấu hình trong `GET /api/admin/overview`):
- **Giao diện trên màn Chat:** Dải thông báo mỏng (`padding: 8px 14px`, nền `var(--status-warning-bg)`, viền `1px solid var(--status-warning-border)`, chữ `var(--status-warning-text)`, bo góc `10px`, có nút `[✕ Ẩn trong phiên này]`):
  > **⚡ Chế độ chạy thử nghiệm (Mock LLM):** Các thẻ văn bản trích dẫn bên dưới được truy xuất **thật 100% từ kho dữ liệu Qdrant ĐH Thăng Long**, nhưng phần tóm tắt hội thoại đang chạy ở chế độ mô phỏng do chưa gắn khóa Vertex AI.
- **Nhãn nhỏ trên từng tin nhắn Mock:** Gắn pill nhỏ `Chế độ thử nghiệm` cạnh tên *Trợ lý Học vụ* ở các tin nhắn có `mode === "mock"` để sinh viên và kỹ sư test phân biệt rõ tin nhắn nào sinh bằng Mock, tin nhắn nào sinh bằng Vertex AI thật sau khi gắn key.

---

### 5.4. Trạng thái Lỗi (Error States Matrix)

| Mã / Tình huống Lỗi | Cách hiển thị trên Giao diện | Hành động Khôi phục cho Người dùng |
| :--- | :--- | :--- |
| **`401 Unauthorized`** *(Token hết hạn / không hợp lệ)* | Toast thông báo vàng ở góc trên phải: *"Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."* | Tự xóa token cũ, lưu đường dẫn hiện tại vào `?redirect=...` và điều hướng mượt về `/login`. |
| **`403 Forbidden` (Tài khoản bị khóa `is_active: false`)** | Hộp thông báo đỏ ngay trên màn hình Đăng nhập hoặc màn hình khóa: *"Tài khoản của bạn hiện đang tạm khóa. Vui lòng liên hệ Quản trị viên học vụ để được hỗ trợ."* | Nút **`[Quay lại trang đăng nhập]`** / đăng xuất sạch session. |
| **`403 Forbidden` (`student` truy cập `/admin/*`)** | Trang thông báo căn giữa sạch sẽ: Icon ổ khóa + *"Khu vực dành riêng cho Quản trị viên hệ thống."* | Nút chính **`[Quay về Tư vấn Học vụ]`** dẫn về `/`. |
| **`500 / 502 / 504` khi gọi `POST /api/chat`** | **KHÔNG xóa mất câu hỏi sinh viên vừa gõ.** Hiển thị hộp lỗi đỏ nhạt ngay dưới tin nhắn: *"Không thể tổng hợp câu trả lời lúc này do máy chủ bận hoặc kết nối AI gián đoạn."* | Nút **`[↻ Thử gửi lại]`** gửi lại đúng payload vừa thất bại chỉ bằng 1 cú bấm. |
| **Mất kết nối mạng (`Network Error / Offline`)** | Thanh thông báo mảnh dính trên cùng: *"Mất kết nối mạng. Vui lòng kiểm tra Wi-Fi/Internet."* | Tự động ẩn thanh cảnh báo và mở khóa nút Gửi ngay khi sự kiện `window.ononline` kích hoạt. |

---

### 5.5. Modal Xác nhận Hành động Nhạy cảm (`ConfirmDialog`)

Mọi thao tác phá hủy hoặc khóa quyền đều phải đi qua `ConfirmDialog` (`max-width: 440px`, khóa cuộn nền, đóng bằng phím `Esc`, focus mặc định vào nút **Hủy** đối với hành động xóa vĩnh viễn để tránh bấm nhầm `Enter`):

| Tình huống | Tiêu đề Modal | Nội dung cảnh báo cụ thể | Nút Hủy | Nút Xác nhận (Màu) |
| :--- | :--- | :--- | :--- | :--- |
| **Sinh viên xóa hội thoại** | `Xóa cuộc trò chuyện này?` | *"Cuộc trò chuyện **“{title}”** và toàn bộ lịch sử tin nhắn sẽ bị xóa vĩnh viễn không thể khôi phục."* | `Hủy bỏ` | `Xóa hội thoại` (`--status-danger-solid`) |
| **Admin khóa người dùng** | `Khóa tài khoản người dùng?` | *"Tài khoản **{full_name} ({email})** sẽ bị đăng xuất và không thể truy cập hệ thống cho tới khi được mở khóa lại."* | `Hủy bỏ` | `Khóa tài khoản` (`--status-danger-solid`) |
| **Admin đổi quyền sang Admin** | `Cấp quyền Quản trị viên?` | *"Người dùng **{full_name}** sẽ có toàn quyền xem thống kê, quản lý tài khoản và xem lịch sử hội thoại trên hệ thống."* | `Hủy bỏ` | `Xác nhận cấp quyền` (`--brand-primary`) |
| **Admin xóa người dùng** | `Xóa vĩnh viễn người dùng?` | *"Tài khoản **{full_name} ({email})** cùng dữ liệu liên quan sẽ bị xóa vĩnh viễn khỏi hệ thống. Nếu chỉ muốn tạm ngưng truy cập, hãy dùng chức năng **Khóa tài khoản**."* | `Giữ lại` | `Xóa vĩnh viễn` (`--status-danger-solid`) |
| **Admin xóa cuộc trò chuyện** | `Xóa cuộc trò chuyện của người dùng?` | *"Bạn sắp xóa vĩnh viễn cuộc trò chuyện **“{title}”** của **{user_name}**. Hành động này không thể hoàn tác."* | `Hủy bỏ` | `Xóa vĩnh viễn` (`--status-danger-solid`) |

---

## 6. Checklist Bàn giao Triển khai cho `RAG Web Frontend Engineer`

Kỹ sư Frontend có thể bắt tay dựng code ngay theo danh sách kiểm tra 10 điểm dưới đây mà không cần đoán bất kỳ hành vi nào:

- [ ] **1. Nhúng Fonts & Design Tokens:** Nhúng Google Fonts `Be Vietnam Pro`, `Inter`, `JetBrains Mono` trong `index.html` và `@import` trực tiếp `/Users/duydo/Documents/equynh/data_thang_long/design/tokens.css` vào stylesheet gốc; cài đặt hook `useTheme()` đồng bộ class `.dark` trên `<html>` và lưu `localStorage`.
- [ ] **2. Auth Flow & Route Guard:** Hoàn thiện lưu JWT Bearer Token, gọi `GET /api/auth/me` khi khởi động app để nạp `{ id, full_name, email, student_code, role, is_active }`; chặn `/admin/*` với `role !== "admin"` và tự chuyển `/login` khi gặp `401`.
- [ ] **3. Form `/login` & `/register`:** Đảm bảo ô input có `font-size: 16px` trên mobile, nút ẩn/hiện mật khẩu, tự chuẩn hóa chữ hoa mã sinh viên (`A45128`) và hiển thị lỗi API chi tiết theo từng trường.
- [ ] **4. Giao diện Chat & Sidebar Hội thoại:** Hỗ trợ tạo cuộc trò chuyện mới, tải danh sách `GET /api/conversations`, đổi tên inline (`PATCH`), xóa có Modal xác nhận (`DELETE`), nhóm theo mốc thời gian và đóng/mở Drawer mượt trên màn hình `375px`.
- [ ] **5. Thanh Bộ lọc Học vụ (`AcademicFilterBar`):** Truyền đúng 5 tham số `topic_slug`, `academic_year`, `cohort`, `year`, `min_year` vào `POST /api/chat` theo đúng danh sách 8 `topic_slug` và mã khóa `K30–K39` / bậc học trong Mục 4.1; hiển thị chip phạm vi đang lọc ở cả Filter Bar và trên ô nhập chat.
- [ ] **6. Render Markdown & Bảng Quy chế:** Gắn class `.tlu-prose` cho câu trả lời AI (hỗ trợ GFM tables, danh sách điều khoản, inline code), bọc `<table>` trong khung `overflow-x-auto` để không tràn ngang trên mobile.
- [ ] **7. Thẻ `CitationCard` chuẩn dữ liệu thực tế:** Xử lý fallback `title || heading_path` khi `title === null`; cảnh báo màu vàng cho văn bản cũ (`year <= 2022`); hỗ trợ bung/thu gọn `snippet`; mở `target_url` và `source_page_url` ở tab mới an toàn (`noopener noreferrer`).
- [ ] **8. Banner & Badge Chế độ `mock`:** Hiển thị `MockVertexBanner` khi `mode === "mock"` (hoặc `vertex_ai` ở trạng thái mock) để người dùng biết Qdrant đang trả trích dẫn thật còn LLM đang chạy chế độ mô phỏng chờ gắn key.
- [ ] **9. Trang Admin (`/admin`, `/admin/users`, `/admin/conversations`):** Dựng đủ 6 thẻ KPI từ `GET /api/admin/overview`; bảng quản lý User có tìm kiếm + lọc `role`/`is_active` và **khóa cứng không cho Admin tự xóa / tự khóa / tự hạ quyền chính mình**; bảng quản lý Hội thoại có lọc theo User và **Slide-over Drawer `540px`** xem chi tiết `messages` + `citations`.
- [ ] **10. Kiểm thử Responsive & Accessibility:** Kiểm tra ở `375px`, `768px`, `1024px`, `1440px` ở cả Light & Dark mode; mọi nút bấm icon có `aria-label` tiếng Việt, vùng chạm mobile `>= 40x40px`, focus ring `var(--focus-ring)` rõ ràng khi điều hướng bằng bàn phím (`Tab`, `Enter`, `Shift+Enter`, `Esc`).
