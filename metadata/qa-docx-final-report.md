# Báo cáo QA Cuối Cùng — Kiểm định Kho Tài liệu DOCX Hợp nhất `doduy1911/data_thang_long`

- **Thời điểm kiểm định:** `2026-12-10 10:59 – 11:18` (UTC+07:00)
- **Nguồn & phạm vi kiểm định:** Nhánh `main` repo GitHub `doduy1911/data_thang_long` tại đúng commit hợp nhất `3120f81ef5e95579aa942431b3639a41ddd6762e` (*"Merge shard-2 into main: unify all 2828 docs & metadata indices"*), kiểm tra chỉ đọc 100% trên bản clone nông độc lập.
- **Độ phủ kiểm tra tự động (Python + DuckDB):**
  - **2.128 / 2.128** tệp `.docx` trên đĩa (`100%`)
  - **2.128 / 2.128** tệp sidecar `.meta.json` trên đĩa (`100%`)
  - **2.828 / 2.828** bản ghi trong `metadata/documents_index.csv` & `metadata/documents_index.jsonl` (tổng hợp từ **5.549** dòng liên kết trong `metadata/source_links.csv`)
- **Đọc đối chiếu mẫu thực tế:** **20** tệp đại diện theo tiêu chí phân tầng (ngắn nhất, dài nhất, có bảng, đủ 6 nhánh phương pháp chuyển đổi, đại diện cả `shard-1` và `shard-2`, tệp `needs_ocr`, tệp từng lỗi ở QA đợt 1) + kiểm tra trực tiếp toàn bộ **17** tệp lọt ngưỡng nghi ngờ trong tập `status="ok"`.

---

## 1. Kết luận QA Cuối Cùng: **ĐẠT CÓ ĐIỀU KIỆN (CONDITIONAL PASS)**

> **Phán quyết nghiệm thu nghiêm ngặt (không mặc nhiên cho pass):**
> Kho hợp nhất tại commit `3120f81` đạt **đồng bộ cấu trúc & chỉ mục tuyệt đối 100% (`0` mồ côi, `0` thiếu file, `0` lỗi ZIP/XML, `0` lộ secret)** và đã khắc phục triệt để **11/11 tệp lỗi P0/P1 của QA Đợt 1** (đặc biệt `pdf2docx` đã khôi phục thành công cho **1.194** tệp PDF, giữ được bảng Word thực sự cho **893** tài liệu).
> Tuy nhiên, trên toàn bộ **1.517** tệp gắn `status="ok"`, kiểm định sâu phát hiện **15 tệp `FAIL` (`0,99%` tập `ok`)** không đạt chất lượng văn bản để nạp trực tiếp vào RAG. Do đó kho được xếp loại **ĐẠT CÓ ĐIỀU KIỆN**: sẵn sàng nạp ngay **1.502 tệp `PASS`** vào hệ thống RAG sau khi loại trừ (hoặc chuyển sang hàng đợi OCR/cào lại) danh sách **15 tệp `FAIL`** nêu tại Mục 3.

### Bảng tổng hợp số lượng nghiệm thu toàn kho (2.828 bản ghi chỉ mục / 2.128 tệp `.docx`)

| Phân nhóm QA | Trạng thái trong Index | Số lượng | Tỷ lệ / 2.128 `.docx` | Tỷ lệ / 2.828 Index | Kết luận sử dụng cho hệ thống RAG |
| --- | --- | ---: | ---: | ---: | --- |
| **`PASS` (Sẵn sàng nạp RAG)** | `ok` | **1.502** | **70,58%** | **53,11%** | **ĐẠT** — nạp trực tiếp vào RAG (`1.496` tệp sạch hoàn toàn + `6` tệp có lưu ý nhỏ vẫn đọc được, tổng **7.467.747** ký tự nội dung thực; lưu ý khử trùng 22 bản sao cùng biểu mẫu) |
| **`FAIL` (Gắn nhầm `ok`, cần lọc ra)** | `ok` *(nhầm)* | **15** | **0,70%** | **0,53%** | **LOẠI KHỎI LÔ NẠP RAG NGAY** (`5` tệp 0 chữ/chỉ ảnh scan, `5` tệp vỏ HTML SPA/Drive 21–50 ký tự, `4` tệp CTĐT lớp OCR lỗi nặng, `1` tệp mã TCVN3 cổ) |
| **`needs_ocr` (Chờ chạy OCR tiếng Việt)** | `needs_ocr` | **611** | **28,71%** | **21,61%** | **Đúng phân loại** — **KHÔNG nạp trực tiếp vào RAG** trước khi chạy OCR từ PDF gốc trên Google Drive |
| **Nguồn lỗi `localhost:18000`** | `broken_source_localhost_url` | **397** | — *(0 file)* | **14,04%** | Đã tách sạch, không sinh `.docx` rác; có thể cứu bằng cách thay host media công khai nếu trường mở lại |
| **Lỗi tải / thiếu trình chuyển `.doc`** | `failed` | **190** | — *(0 file)* | **6,72%** | Đã tách sạch; **157/190** tệp có thể thu hồi ngay nếu cài LibreOffice (`soffice`) để đổi `.doc` → `.docx` |
| **Thư mục Google Drive (`/folders/`)** | `unsupported_gdrive_folder` | **63** | — *(0 file)* | **2,23%** | Đã chặn 100% không cào vỏ HTML thư mục sang `.docx`; cần crawler duyệt file con nếu muốn mở rộng |
| **Bị chặn quyền / xóa trên GDrive** | `blocked` | **34** | — *(0 file)* | **1,20%** | File nguồn trên Google Drive yêu cầu quyền truy cập hoặc đã bị chủ sở hữu gỡ |
| **Định dạng phi văn bản (ảnh/video)** | `unsupported` | **16** | — *(0 file)* | **0,57%** | File nguồn trên Google Drive là ảnh JPEG (11), video MP4 (3), binary không rõ (2) |
| **TỔNG CỘNG** | **7 trạng thái (`0 pending`)** | **2.828** *(2.128 `.docx`)* | **100,00%** | **100,00%** | **1.502 tệp `PASS` nạp ngay** · **611 `needs_ocr`** · **15 `FAIL`** · **700 không sinh `.docx`** |

---

## 2. Kết quả Kiểm định theo 4 Hạng mục Bắt buộc

### 2.1. Hạng mục 1 — Đồng bộ kho, chỉ mục & tính toàn vẹn cấu trúc (100% ĐẠT TUYỆT ĐỐI)

| Tiêu chí kiểm tra (trên 100% kho tại commit `3120f81`) | Kết quả thực đo | Đánh giá |
| --- | --- | --- |
| Tổng tệp `.docx` trên đĩa (`docs/**/*.docx`) | **2.128** | **ĐẠT** (khớp chính xác `1.517 ok + 611 needs_ocr = 2.128`) |
| Tổng tệp `.meta.json` trên đĩa (`docs/**/*.meta.json`) | **2.128** | **ĐẠT** (khớp 1:1 với `.docx`, `0` tệp thiếu sidecar, `0` tệp lạ trong `docs/`) |
| Đồng bộ `documents_index.csv` ↔ `documents_index.jsonl` | **2.828 == 2.828 dòng** | **ĐẠT** (`0` sai lệch trên toàn bộ 17 cột; `0` `doc_id` trùng; `0` `target_url` trùng; `0` xung đột `docx_path`) |
| Tệp mồ côi trên đĩa / tệp thiếu trên đĩa / tệp rác của dòng `failed` | **0 / 0 / 0** | **ĐẠT** (việc gộp `shard-2` vào `main` và dọn tệp mồ côi đã sạch tuyệt đối) |
| Đồng bộ nội dung `.meta.json` ↔ chỉ mục trung tâm | **2.128 / 2.128 khớp 100%** | **ĐẠT** (đầy đủ 22 trường chuẩn trên cả 2.128 tệp `.meta.json`, khớp 100% `doc_id`, `status`, `extraction_method`, `target_url`, `source_page_url`, `topic_slug`, `year`) |
| Kiểm tra cấu trúc ZIP (`is_zipfile`), CRC (`testzip()`), XML & `python-docx` | **2.128 / 2.128 hợp lệ** | **ĐẠT** (`0` lỗi CRC, `100%` có `word/document.xml` & `docProps/core.xml`, mở sạch bằng `python-docx`) |
| Quét rò rỉ bảo mật (token, cookie, API key, Bearer, private key) | **0 phát hiện** | **ĐẠT** (quét 100% nội dung + `core_properties` của 2.128 `.docx`, 2.128 `.meta.json`, 3 tệp `metadata/*` và `scripts/*`) |

---

### 2.2. Hạng mục 2 — Xác minh khắc phục lỗi P0/P1 từ QA Đợt 1 & Chất lượng 1.517 tệp `status="ok"`

#### A. Đối chiếu kết quả sửa lỗi P0/P1 từ QA Đợt 1 (11/11 tệp lỗi cũ đã được xử lý đúng)
1. **[Đã khắc phục 100%] Lỗi cào vỏ HTML thư mục Google Drive (`/folders/`):**
   - **0 tệp** URL `/folders/` còn lọt vào `status="ok"` (3 tệp lỗi đợt 1 đã được gỡ sạch `.docx` rác và gộp cùng toàn bộ thư mục GDrive thành **63 bản ghi `unsupported_gdrive_folder`**).
2. **[Đã khắc phục 100%] Lỗi `pdf2docx` bị nuốt ngoại lệ (`Rect.get_area` trên PyMuPDF mới) & vỡ bảng lịch khám sức khỏe:**
   - Bản vá `_patch_pymupdf_for_pdf2docx()` đã giúp **`1.194 / 1.217` tệp PDF `ok` (`98,11%`) chuyển đổi thành công bằng `pdf2docx`** (so với `0%` ở đợt 1).
   - Cả **4 tệp lịch khám sức khỏe** từng bị `FAIL-C` ở đợt 1 (`3896df701789`, `80aba9cb0e5e`, `f6d96346fa89`, `a573b869efae`) nay đều chuyển bằng `pdf2docx`, giữ nguyên **4 bảng Word (`w:tbl`) 3 cột `STT | THỜI GIAN | NGÀNH`** ánh xạ chính xác từng khung giờ với từng ngành, đồng thời sửa sạch tên tệp từ `__tai-day.docx` sang `__thong-bao-v-v-kham-suc-khoe-cho-sinh-vien-thang-long-university.docx`.
   - Số tệp `ok` bị dồn toàn bộ văn bản dài (>800 ký tự) vào 1 đoạn văn duy nhất giảm từ `47,2%` xuống **`0 tệp`**. Số tệp bị chèn khoảng trắng nội từ (`đ ại h ọc`) từ ≥3 vị trí giảm xuống **`0 tệp`**.
3. **[Đã khắc phục 100%] Bảng metadata hiển thị đầu văn bản cho mọi phương pháp chuyển đổi:**
   - **`1.517 / 1.517` tệp `ok` (`100%`)** và **`611 / 611` tệp `needs_ocr` (`100%`)** đều có bảng metadata 7 dòng ở đầu thân `.docx` nhờ hàm `prepend_metadata_table()`.
4. **[Đã khắc phục 99,95%] Lỗi tên tệp anchor chung chung & phân loại nhầm năm `2027`:**
   - Số tệp trên đĩa bị xếp vào thư mục năm `2027` do cụm *"năm học 2026 - 2027"* giảm từ `34` xuống **`0 tệp`** (hàm `infer_year` đã ưu tiên `YEAR_RANGE_RE.group(1)`).
   - Toàn bộ 2.128 tệp trên đĩa không còn bất kỳ tệp nào mang đuôi `__tai-day.docx`, `__day.docx` hay `__legacy-embedded-document.docx` (chỉ còn đúng **1 tệp** `07fc6c99ef07__thang-long-university.docx` do cả `source_title` ở trang gốc cũng chỉ ghi `"Thang Long University"`).
5. **[Đã khắc phục phần lớn, còn lọt 15 tệp biên] Lọc lớp OCR rác & tệp rỗng / vỏ HTML:**
   - Bộ lọc `is_garbage_ocr_text()` (`vi_ratio < 0.02`) đã chặn thành công **21 tệp PDF có lớp OCR tiếng Anh rác hoàn toàn** (gồm đủ 4 tệp `FAIL-B` của đợt 1: `296f94883ce8`, `006ca69941c0`, `2254acbca351`, `56757eb1b307`) sang `needs_ocr`.
   - **Tuy nhiên còn lọt 15 tệp biên vào `status="ok"`** do 4 kẽ hở kỹ thuật nhỏ (chi tiết tại Mục 3).

#### B. Thống kê chất lượng chuyển đổi thực tế trên toàn bộ 1.517 tệp `status="ok"`

| Phương pháp (`extraction_method`) | Định dạng gốc | Số tệp `ok` | Tỷ lệ / 1.517 | Số tệp có bảng Word thực (`w:tbl`) | Số tệp có ảnh nhúng (`word/media`) | Độ dài nội dung thực (Min / Trung vị / Max ký tự) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `pdf2docx` | `pdf` | **1.194** | **78,71%** | **655** (`54,86%`) | **495** | `0` / `1.258` / `118.426` |
| `direct_docx` | `docx` | **185** | **12,20%** | **167** (`90,27%`) | **85** | `0` / `2.186` / `136.687` |
| `openpyxl_to_docx` | `xlsx` | **69** | **4,55%** | **69** (`100,00%`) | **0** | `358` / `3.498` / `25.887` |
| `openpyxl_compact_text` | `xlsx` *(>200 dòng / >15 cột)* | **39** | **2,57%** | **2** (`5,13%`) | **0** | `2.190` / `21.498` / `501.430` |
| `pypdf_text` | `pdf` *(fallback khi >45MB / lỗi `pdf2docx`)* | **23** | **1,52%** | **0** (`0,00%`) | **0** | `2.558` / `24.214` / `181.344` |
| `html_bs4` | `html` | **7** | **0,46%** | **0** (`0,00%`) | **0** | `21` / `21` / `2.809` *(5/7 tệp là FAIL)* |
| **Tổng cộng (`status="ok"`)** | — | **1.517** | **100,00%** | **893 (`58,87%`)** | **580 (`38,23%`)** | **Tổng `8.018.647` ký tự** (`P10=678`, `Median=1.404`, `P90=6.380`) |

- **Kiểm tra bảng mã, font & Unicode trên 1.517 tệp `ok`:**
  - Ký tự thay thế `\ufffd`: **0 tệp**. Ký tự điều khiển XML lạ: **0 tệp**. Lỗi `(cid:...)`: **0 tệp**. Lỗi VNI-Windows: **0 tệp**. Lỗi UTF-8 giải mã nhầm Latin-1: **0 tệp**.
  - Bảng mã **TCVN3 (`.VnTime`) cổ**: phát hiện **1 tệp** (`6438f85f2124` — đã đưa vào danh sách `FAIL`).
  - Ký tự vùng PUA (`U+E000..U+F8FF`): **11 tệp** có ký tự bullet trang trí của font Wingdings/Symbol (ví dụ `` trong `74b643ef3db1`), phần chữ tiếng Việt xung quanh hoàn toàn chuẩn Unicode, không ảnh hưởng RAG.
  - Tổ hợp **Unicode NFD** còn sót: **90 / 1.517 tệp `ok`** (chủ yếu từ nhánh `pdf2docx` và `direct_docx`, vì hai nhánh này giữ nguyên XML gốc của PDF/Word thay vì đi qua `write_text_to_docx()`). Khuyến nghị chạy `unicodedata.normalize("NFC", text)` ở bước chunking trước khi tạo embedding/BM25 cho RAG.
  - **Dính chữ không khoảng trắng trên `pypdf_text`:** có **4 tệp** thông báo thực tập Kyodai-JTB (`3645f08e5c07`, `7f1afa9f5cba`, `c1f37e897803`, `e13cdb1e45d0` — cùng 1 mẫu PDF gốc) bị dính từ kiểu `"ChươngtrìnhInternshipJTBlàchươngtrìnhthựctập"` do PDF gốc thiết kế dàn trang đặc biệt khiến `pdf2docx` lỗi và `pypdf` không tách được khoảng trắng (vẫn giữ trong `PASS` kèm cảnh báo nhẹ vì tiêu đề + metadata rõ ràng, hoặc có thể chuyển lại bằng PyMuPDF `page.get_text("words")`).
- **Kiểm tra `core_properties` trên toàn bộ 2.128 tệp `.docx`:**
  - **`2.127 / 2.128` tệp (`99,95%`)** có `core_properties.comments` là **JSON hợp lệ** chứa đủ `doc_id`, `target_url`, `discovered_at`.
  - Chỉ có **1 tệp** (`b2be4e5795bc`) có URL Google Forms kèm tham số `fbclid` dài làm chuỗi JSON vượt 250 ký tự nên rơi vào nhánh `fallback_kv` (`doc_id=b2be4e5795bc; discovered_at=...`, mất `target_url` trong `core_properties.comments`, nhưng `target_url` vẫn còn đầy đủ trong bảng metadata đầu văn bản và trong `.meta.json`).
  - Ghi chú nhỏ: `README.md` dòng 23 ghi `comments` chứa cả `source_page_url`, thực tế code chỉ ghi `doc_id`, `target_url`, `discovered_at` để vừa giới hạn 255 ký tự của Word (`source_page_url` đã nằm ở bảng đầu trang và `.meta.json` nên hoàn toàn không mất dữ liệu).
- **Kiểm tra trùng lặp nội dung văn bản trong tập `ok`:**
  - Mặc dù **100% `target_url` và `drive_file_id` là duy nhất** (`0` tệp trùng URL nguồn), có **9 nhóm hash nội dung trùng nhau** (gồm **31 tệp**, tương đương **22 bản sao dư nội dung**) do nhà trường đăng tải lại cùng một biểu mẫu đính kèm (ví dụ: mẫu Sơ yếu lý lịch tiếng Nhật `履歴書` dùng chung cho các đợt thực tập Sunrise / Kyodai-JTB / OMDO, hoặc cùng một quy định thi nói Tiếng Anh không chuyên qua các học kỳ) lên nhiều file Google Drive khác nhau. Khi nạp RAG có thể giữ tất cả (vì mỗi tệp gắn với metadata thông báo/đợt tuyển khác nhau) hoặc khử trùng ở tầng chunk theo `content_sha256`.

---

## 3. Danh sách Chi tiết 15 Tệp `FAIL` (Đang gắn `status="ok"`, cần lọc khỏi lô nạp RAG)

| # | Mã `doc_id` | Nhóm lỗi | Phương pháp | Ký tự thực | Đường dẫn tệp `.docx` | Bằng chứng lỗi thực tế & Nguyên nhân lọt | Hướng xử lý đề xuất |
| ---: | --- | --- | --- | ---: | --- | --- | --- |
| 1 | `68705aec1175` | **FAIL-1** (0 chữ thực / chỉ ảnh scan) | `pdf2docx` | **0** *(2 ảnh)* | `docs/hoc-vu/2021/68705aec1175__danh-sach-thi-sinh-thi-do-nang-khieu-dai-hoc-he-chinh-quy-nganh.docx` | Thân `.docx` không có bất kỳ chữ nào ngoài bảng metadata; chỉ nhúng 2 ảnh trang scan (lọt qua vì `pypdf` đọc thấy ≥40 ký tự nhiễu nhưng `pdf2docx` chỉ xuất ảnh) | Chuyển `status` sang `needs_ocr` để chạy OCR tiếng Việt |
| 2 | `ec4126be0b81` | **FAIL-1** (0 chữ thực / rỗng hoàn toàn) | `pdf2docx` | **0** *(0 ảnh)* | `docs/hoc-vu/2026/ec4126be0b81__mau-van-bang-emba-thang-long-university.docx` | Tệp *Mẫu văn bằng EMBA* có `0` đoạn văn, `0` bảng nội dung và `0` ảnh nhúng (`37 KB` chỉ gồm khung XML + bảng metadata) | Chuyển sang `needs_ocr` / render ảnh từ PDF gốc để OCR |
| 3 | `159243eef0f7` | **FAIL-1** (0 chữ thực / chỉ ảnh scan) | `pdf2docx` | **0** *(1 ảnh)* | `docs/quy-che-quy-dinh/2023/159243eef0f7__quyet-dinh-ban-hanh-ban-mo-ta-chuong-trinh-dao-tao-trinh-do-thac.docx` | Quyết định CTĐT Thạc sĩ: `0` ký tự văn bản trong thân `.docx`, chỉ chứa 1 ảnh trang scan | Chuyển `status` sang `needs_ocr` |
| 4 | `fcfcc6db8803` | **FAIL-1** (0 chữ thực / chỉ ảnh scan) | `pdf2docx` | **0** *(1 ảnh)* | `docs/quy-che-quy-dinh/2023/fcfcc6db8803__quyet-dinh-ban-hanh-ban-mo-ta-chuong-trinh-dao-tao-trinh-do-thac.docx` | Quyết định CTĐT Thạc sĩ: `0` ký tự văn bản trong thân `.docx`, chỉ chứa 1 ảnh trang scan | Chuyển `status` sang `needs_ocr` |
| 5 | `a2203fc2bafc` | **FAIL-1** (0 chữ thực / GDoc chứa ảnh) | `direct_docx` | **0** *(1 ảnh)* | `docs/quy-che-quy-dinh/2026/a2203fc2bafc__quyet-dinh-v-v-phe-duyet-mau-phoi-van-bang-trinh-do-tien-si-than.docx` | File Google Docs gốc chỉ dán 1 bức ảnh chụp Quyết định phê duyệt mẫu phôi văn bằng Tiến sĩ (`0` chữ thực); nhánh `direct_docx` không kiểm tra độ dài text | Chuyển `status` sang `needs_ocr` (trích ảnh trong `word/media/` để OCR) |
| 6 | `ab3039e58b2a` | **FAIL-2** (Vỏ HTML SPA rỗng) | `html_bs4` | **21** | `docs/hoc-vu/2020/ab3039e58b2a__thong-bao-ket-qua-phuc-tra-bai-thi-hkii-nhom-2-nam-hoc-2020-2021.docx` | `target_url` trỏ về trang chủ `http://thanglong.edu.vn/`; `html_bs4` chỉ lấy được đúng 21 ký tự `<title>` `"Thang Long University"` | Loại bỏ khỏi kho tài liệu RAG (`status="failed"` / link rác ở bài gốc) |
| 7 | `22f6253903e3` | **FAIL-2** (Vỏ HTML SPA rỗng) | `html_bs4` | **21** | `docs/quy-che-quy-dinh/2021/22f6253903e3__huong-dan-dang-ki-truc-tuyen-xet-tuyen-hoc-ba-va-xet-tuyen-ket-h.docx` | `target_url` là link bài viết `.html` cũ của web trường (render bằng JS/SPA), `requests` + `html_bs4` chỉ thu được đúng chuỗi `"Thang Long University"` | Loại khỏi lô tài liệu đính kèm hoặc render bằng trình duyệt nếu cần lấy bài viết |
| 8 | `7f173fe42c84` | **FAIL-2** (Vỏ HTML SPA rỗng) | `html_bs4` | **21** | `docs/thi-va-danh-gia/2024/7f173fe42c84__thong-bao-v-v-thay-doi-lich-thi-tieng-anh-vuot-cap-danh-cho-sinh.docx` | `target_url` là link `.html` cũ trên `thanglong.edu.vn`, thân `.docx` chỉ có đúng 21 ký tự `"Thang Long University"` | Loại khỏi lô tài liệu đính kèm hoặc cào bằng trình duyệt |
| 9 | `1e25acb7d443` | **FAIL-2** (Vỏ HTML SPA rỗng) | `html_bs4` | **21** | `docs/tuyen-sinh-sau-dai-hoc/2025/1e25acb7d443__thong-tin-tuyen-sinh-2025-thang-long-university.docx` | `target_url` là link `.html` cũ trên `thanglong.edu.vn`, thân `.docx` chỉ có đúng 21 ký tự `"Thang Long University"` | Loại khỏi lô tài liệu đính kèm hoặc cào bằng trình duyệt |
| 10 | `b97a03c4f1e0` | **FAIL-2** (Vỏ HTML trang xem Excel GDrive) | `html_bs4` | **50** | `docs/hoc-vu/2023/b97a03c4f1e0__danh-sach-sinh-vien-dang-ky-lam-bao-cao-thuc-tap-hoc-ky-i-nhom-2.docx` | `target_url` có dạng `docs.google.com/file/d/1fs3gSyeo.../edit?filetype=msexcel` chưa được regex `extract_drive_info()` bắt (regex chỉ bắt `drive.google.com/file/d/`), nên tải nhầm vỏ HTML tiêu đề `"BCTT_ KỲ 1 NHÓM 2MỚI NHẤT 31-8.xlsx - Google Drive"` thay vì file `.xlsx` thật | Tải lại qua `drive.google.com/uc?export=download&id=1fs3gSyeo3U2cdtp_xnxpOv3hnIbPnOU8` và chuyển bằng `openpyxl` |
| 11 | `b9a02ce37c65` | **FAIL-3** (Lớp OCR lỗi nặng lọt ngưỡng) | `pypdf_text` | **65.249** | `docs/dang-ky-hoc-va-lich-hoc/2020/b9a02ce37c65__ban-mo-ta-chuong-trinh-dao-tao-va-de-cuong-chi-tiet-hoc-phan-nga.docx` | CTĐT Marketing 2020 có lớp OCR đa ngữ lỗi nặng (`vn_ratio = 6,61%` > ngưỡng `2%` do lẫn các chữ `ô, ü, â, ç`, nhưng chứa **295 từ vỡ**: *"BQ GLAO DUC VA DAO TO... TRIJNG DiI HQC THANG LONG... CH1XNG TR!NIH"*) | Chuyển `status` sang `needs_ocr` để chạy lại OCR tiếng Việt sạch |
| 12 | `e4c1b25e4286` | **FAIL-3** (Lớp OCR lỗi nặng lọt ngưỡng) | `pypdf_text` | **181.344** | `docs/dang-ky-hoc-va-lich-hoc/2022/e4c1b25e4286__ban-mo-ta-chuong-trinh-dao-tao-va-de-cuong-chi-tiet-hoc-phan-nga.docx` | CTĐT Marketing 2022 có lớp OCR lỗi nặng (`vn_ratio = 6,33%`, **771 từ vỡ**: *"TJO CONG HOA xA HOI CHU NGHiA VIT NAM... BAN MO TA CH1XaNG TRiNH DAO TiO... h9cphEn"*) | Chuyển `status` sang `needs_ocr` để chạy lại OCR tiếng Việt sạch |
| 13 | `4b2fe9d0b7cd` | **FAIL-3** (Lớp OCR lỗi nặng lọt ngưỡng) | `pypdf_text` | **153.845** | `docs/hoc-vu/2022/4b2fe9d0b7cd__ban-mo-ta-chuong-trinh-dao-tao-va-de-cuong-nganh-cong-nghe-thong.docx` | CTĐT Công nghệ thông tin 2022 có lớp OCR lỗi nặng (`vn_ratio = 6,19%`, **623 từ vỡ**: *"CQNG HOA xA HQI CHU NGHIA VIT NAM / TRIJNG DiJ HQC... th6ng, tk4ng"*) | Chuyển `status` sang `needs_ocr` để chạy lại OCR tiếng Việt sạch |
| 14 | `ae2d21068228` | **FAIL-3** (Lớp OCR lỗi nặng lọt ngưỡng) | `pypdf_text` | **149.488** | `docs/hoc-vu/2022/ae2d21068228__ban-mo-ta-chuong-trinh-dao-tao-va-de-cuong-nganh-tri-tue-nhan-ta.docx` | CTĐT Trí tuệ nhân tạo 2022 có lớp OCR lỗi nặng (`vn_ratio = 6,77%`, **604 từ vỡ**: *"BOGIAODUCVADAOTAO CONG HOA xA HO! CfftJ NGHtA VI1T NAM / TRU1NG DAI HQC... CH1fONG"*) | Chuyển `status` sang `needs_ocr` để chạy lại OCR tiếng Việt sạch |
| 15 | `6438f85f2124` | **FAIL-4** (Bảng mã TCVN3 `.VnTime` cổ) | `pdf2docx` | **862** | `docs/quy-che-quy-dinh/2025/6438f85f2124__thu-tuc-nhap-hoc-sinh-vien-dai-hoc-chinh-quy-khoa-38-nam-2025-th.docx` | Sơ đồ vị trí nhập học K38 dùng font TCVN3 không ánh xạ Unicode: toàn bộ văn bản bị vỡ thành *"S¥ §å VÞ TRÝ NHËP HäC k38 - tÇng 1 nhµ th­ viÖn / bµn chuyÓn sinh ho¹t ®oµn"* (embedding/BM25 không thể hiểu) | Chuyển mã TCVN3 → Unicode cho toàn bộ text run/cell trong `.docx` (hoặc chạy OCR) |

---

## 4. Kiểm định Nhóm `needs_ocr` (611 tệp) & Nhóm Không Sinh `.docx` (700 bản ghi)

### 4.1. Nhóm `status="needs_ocr"` — **611 tệp `.docx` trên đĩa** (100% là PDF scan / PDF có lớp OCR rác)
- **Cơ cấu phân loại:**
  - `pdf2docx_low_text_length`: **515 tệp** (`84,29%`) — `pdf2docx` đã chạy thành công và **nhúng sẵn ảnh trang scan gốc vào `word/media/*`** (**526 / 611** tệp `needs_ocr` có sẵn ảnh trang tài liệu bên trong `.docx`), rất thuận lợi nếu muốn trích ảnh trực tiếp từ `.docx` để chạy OCR mà không cần tải lại PDF.
  - `pypdf_low_text_length`: **75 tệp** (`12,27%`) — PDF scan nặng (>45 MB khi xuất ảnh qua `pdf2docx` hoặc `pdf2docx` lỗi) nên rơi về tệp `.docx` giữ chỗ chỉ chứa bảng metadata + câu `[CẢNH BÁO: Tệp PDF gốc có thể là bản scan...]`.
  - `*_garbage_ocr_layer(...)`: **21 tệp** (`3,44%`) — PDF scan có lớp OCR tiếng Anh vỡ chữ (`vi_ratio` từ `0,0000` đến `0,0004`) đã được bộ lọc mới bắt đúng sang `needs_ocr` (trong đó 10 tệp đi qua `pdf2docx` còn giữ một ít mảnh text rác 2–4.754 ký tự cùng ảnh scan).
- **Quy tắc bắt buộc khi nạp RAG:** Toàn bộ **611 tệp `needs_ocr`** phải được lọc theo `status == "ok"` trong `metadata/documents_index.jsonl` để **không nạp vào vector DB** cho tới khi hoàn tất pipeline OCR tiếng Việt.

### 4.2. Phân tích nguyên nhân gốc trên **190 bản ghi `failed`**, **34 bản ghi `blocked`** và các nhóm không tải được

#### 1. Nhóm `failed` (**190 bản ghi** — 0 tệp `.docx` rác trên đĩa):
| Nhóm nguyên nhân gốc trong 190 bản ghi `failed` | Số lượng | Tỷ lệ / 190 | Giải thích thực trạng nguồn & Khả năng thu hồi |
| --- | ---: | ---: | --- |
| **1. Thiếu LibreOffice (`missing_libreoffice_for_legacy_doc`)** | **157** | **82,63%** | Tệp tải về từ Google Drive thành công và được nhận diện đúng là **Word nhị phân cũ `.doc` (`OLE2 \xD0\xCF\x11\xE0`)**, chủ yếu ở các thông báo giai đoạn 2020–2021 (107 tệp năm 2020, 28 tệp năm 2021). Do máy chạy worker chưa cài `soffice`/`libreoffice` nên script dừng an toàn và ghi `error=""`, `extraction_method="missing_libreoffice_for_legacy_doc"`. **Có thể thu hồi gần như 100% (157 tệp)** chỉ bằng cách cài LibreOffice và chạy lại script trên các dòng `failed`. |
| **2. HTTP `404 Not Found` từ nguồn** | **16** | **8,42%** | **13** file Google Drive đã bị chủ sở hữu xóa hẳn (`drive.usercontent.google.com/download` trả 404) + **3** file PDF công khai năm 2024 trên `thanglong.edu.vn/introduction/*.pdf` đã bị gỡ khỏi máy chủ trường. Không thể tải từ nguồn công khai. |
| **3. Lỗi kết nối HTTPS / hết lượt retry (`Max retries exceeded`)** | **10** | **5,26%** | **8** liên kết Google Drive gặp lỗi mạng/timeout tạm thời sau 3 lần thử + **1** link `beta.thanglong.edu.vn` (môi trường beta nội bộ không mở) + **1** link `xettuyen.thanglong.edu.vn`. Có thể chạy retry riêng 8 link Google Drive để vớt thêm. |
| **4. Ký tự điều khiển / NULL byte làm lỗi XML `python-docx`** | **5** | **2,63%** | Văn bản trích từ PDF chứa ký tự control ASCII (`0x00–0x1F` ngoài `\t\n\r`) khiến `lxml` của `python-docx` từ chối ghi (`All strings must be XML compatible...`). **Thu hồi được 100%** bằng cách lọc `re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)` trước khi gọi `doc.add_paragraph()`. |
| **5. HTTP `401 Unauthorized` trên Google Sheets** | **2** | **1,05%** | 2 bảng tính Google Sheets (`docs.google.com/spreadsheets/d/.../export?format=xlsx`) đã khóa quyền chia sẻ công khai, trả mã 401. |

#### 2. Nhóm `blocked` (**34 bản ghi** — 100% trên `drive.google.com`):
- Cả **34/34** bản ghi đều là liên kết `drive_file` (`26 embed`, `8 document`) mà khi gọi endpoint tải về, Google Drive trả lại trang HTML yêu cầu đăng nhập / xin quyền truy cập (*"You need access"*) thay vì luồng byte tài liệu. Script đã nhận diện đúng `ftype == "html" and rec["drive_kind"]` và chặn sạch, không để lọt trang báo lỗi Google Drive nào vào kho `.docx`.

#### 3. Các nhóm nguồn lỗi / ngoài phạm vi tệp văn bản đơn lẻ (**476 bản ghi**):
- **`broken_source_localhost_url` (397 bản ghi):** 100% là lỗi cấu hình CMS khi trường di chuyển dữ liệu cũ, xuất nhầm đường dẫn nội bộ `http://localhost:18000/storage/v1/object/public/media/legacy/thanglong/<YYYY-MM>/<ten_file>.pdf|.doc` ra HTML công khai. Đã được phân loại riêng, không gây treo mạng.
- **`unsupported_gdrive_folder` (63 bản ghi):** 100% là link thư mục Google Drive (`/drive/folders/<id>`), phần lớn chứa bộ đề cương chi tiết học phần các ngành. Đã được chặn sạch không sinh `.docx` vỏ HTML.
- **`unsupported` (16 bản ghi):** Tệp trên Google Drive thực chất là ảnh rời `image/jpeg` (**11**), video `video/mp4` (**3**) và tệp nhị phân `application/octet-stream` không rõ định dạng (**2**).

---

## 5. Nhận xét Đối chiếu từ 20 Tệp Mẫu Thực tế (Cả 2 Shard & Đủ 6 Phương pháp)

1. **Nhóm `pdf2docx` có bảng phức tạp (`b71524c935a0`, `14a9bf613612`, `3896df701789`):** Giữ nguyên vẹn cấu trúc bảng Word nhiều cột (`TT | Mã SV | Họ và tên | Lớp CN | Mã môn | Tên môn` hoặc `STT | THỜI GIAN | NGÀNH`), dấu tiếng Việt chuẩn xác, đọc rất tốt cho cả người dùng lẫn bộ parser bảng của RAG.
2. **Nhóm `direct_docx` từ cả 2 shard (`244c99b0b334`, `ef3fdb3bf295`, `4a10d1c28a8a`, `39b5d841cebc`):** Giữ nguyên toàn bộ định dạng Word gốc của Phòng Đào tạo / Bộ môn Ngôn ngữ Anh (quốc hiệu, tiêu ngữ, bảng danh sách 65 lớp hủy/ghép, khung đề thi nói tiếng Anh), bảng metadata 7 dòng được chèn lên đầu tài liệu sạch sẽ, không làm hỏng phần thân dưới.
3. **Nhóm bảng tính Excel `openpyxl_to_docx` & `openpyxl_compact_text` (`bf2d375546ef`, `5433593c31de`, `74ae089d9176` — 334.976 ký tự, `d5589b256d31` — 501.430 ký tự):** Các bảng vừa (<200 dòng, ≤15 cột) được dựng thành bảng Word chuẩn; các danh sách sinh viên khổng lồ (2.600–9.900 dòng như điểm sinh hoạt đầu khóa K36, danh sách khám sức khỏe K33–K36) được chuyển sang dòng phân cách bằng ` | ` gọn nhẹ, giữ đủ tiêu đề cột và mã sinh viên, không làm treo Word hay vượt giới hạn dung lượng GitHub.
4. **Nhóm tài liệu ngoại ngữ hợp lệ (`d9e1c71ec297` tiếng Anh, `25ec01928ffc` tiếng Trung, `6625aaafa6da` & `6b80558d286c` tiếng Nhật):** Dù tỷ lệ dấu tiếng Việt `0%–1%`, kiểm tra thực tế xác nhận đây là đề cương thi nói của Khoa Tiếng Anh, thư mời hội thảo quốc tế Đông Á và mẫu lý lịch thực tập Nhật Bản `履歴書` hoàn toàn hợp lệ, sạch chữ, đúng nghiệp vụ học vụ của trường.

---

## 6. Khuyến nghị Hành động Cụ thể để Chốt Nạp RAG

1. **Để nạp RAG ngay lập tức (không cần chờ cào lại):**
   - Lấy danh sách `status == "ok"` trong `metadata/documents_index.jsonl` (**1.517** tệp) và **loại trừ 15 `doc_id` thuộc danh sách `FAIL` ở Mục 3** → thu được đúng **1.502 tệp `PASS` sạch 100%** (**7,47 triệu ký tự**).
   - Ở bước tiền xử lý văn bản trước khi chunking RAG, bật `unicodedata.normalize("NFC", text)` để đồng nhất 90 tệp còn tổ hợp dấu NFD.
2. **Nếu muốn vá triệt để 15 tệp `FAIL` + thu hồi thêm ~163 tài liệu trong một lượt chạy ngắn:**
   - Chuyển **9 tệp** (`5` tệp `FAIL-1` 0 chữ + `4` tệp `FAIL-3` CTĐT lỗi lớp OCR) từ `ok` sang `needs_ocr`; xóa/đánh dấu `failed` cho **4 tệp** `FAIL-2` vỏ HTML SPA 21 ký tự (`ab3039e58b2a`, `22f6253903e3`, `7f173fe42c84`, `1e25acb7d443`).
   - Mở rộng `DRIVE_FILE_RE` bắt cả `docs.google.com/file/d/([a-zA-Z0-9_-]+)` để tải đúng bảng Excel của `b97a03c4f1e0`; giải mã TCVN3 → Unicode cho tệp sơ đồ nhập học K38 (`6438f85f2124`).
   - Cài LibreOffice (`brew install --cask libreoffice`) và lọc bỏ ký tự điều khiển XML (`[\x00-\x08\x0b\x0c\x0e-\x1f]`) rồi chạy lại trên tập `failed` để thu hồi thêm **157 tệp `.doc` cũ + 5 tệp lỗi ký tự XML = 162 tệp**.
