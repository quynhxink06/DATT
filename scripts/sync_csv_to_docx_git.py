#!/usr/bin/env python3
"""
Tải tài liệu từ file CSV link Đại học Thăng Long, chuyển sang định dạng DOCX,
tổ chức thư mục & chỉ mục theo metadata của CSV để dễ tìm kiếm/nạp RAG,
và tự động commit + push lên GitHub (repo data_thang_long).

Schema CSV đầu vào:
  source_page_url,source_title,target_url,target_title,link_type,topic,
  discovered_at,check_status,error
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import unicodedata
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

VN_TZ = timezone(timedelta(hours=7))

DRIVE_FOLDER_RE = re.compile(r"drive\.google\.com/drive/(?:u/\d+/)?folders/([a-zA-Z0-9_-]+)")
DRIVE_FILE_RE = re.compile(r"drive\.google\.com/file/d/([a-zA-Z0-9_-]+)")
DRIVE_OPEN_RE = re.compile(r"drive\.google\.com/(?:open|uc)\?.*[?&]id=([a-zA-Z0-9_-]+)")
GDOCS_RE = re.compile(r"docs\.google\.com/document/d/([a-zA-Z0-9_-]+)")
GSHEETS_RE = re.compile(r"docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]+)")
GSLIDES_RE = re.compile(r"docs\.google\.com/presentation/d/([a-zA-Z0-9_-]+)")
YEAR_RANGE_RE = re.compile(r"\b(20[1-3]\d)\s*[-–—/]\s*(20[1-3]\d)\b")
YEAR_RE = re.compile(r"\b(20[1-3]\d)\b")

GENERIC_TITLES = {
    "tại đây",
    "tai day",
    "đây",
    "day",
    "xem tại đây",
    "xem tai day",
    "xem chi tiết",
    "chi tiết",
    "tải về",
    "download",
    "legacy embedded document",
    "here",
    "link",
    "click here",
    "xem thêm",
    "file đính kèm",
    "tài liệu đính kèm",
}

VI_ACCENTED_CHARS = set(
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)
OCR_GARBAGE_TOKEN_RE = re.compile(
    r"(?:[A-Za-z][0-9][A-Za-z]|[a-z][0-9]{1,2}[a-z]|[A-Za-z]+[£¥§©®¢¬][A-Za-z]*|[£¥§©®¢¬][A-Za-z]+)"
)

TOPIC_RULES: list[tuple[str, list[str]]] = [
    ("hoc-bong", ["học bổng", "hoc bong", "scholarship"]),
    ("hoc-phi", ["học phí", "hoc phi", "miễn giảm", "thu tiền", "lệ phí"]),
    ("tot-nghiep", ["tốt nghiệp", "tot nghiep", "bằng tốt nghiệp", "xét tốt nghiệp", "chuẩn đầu ra"]),
    ("thi-va-danh-gia", ["lịch thi", "kỳ thi", "phúc khảo", "điểm thi", "topik", "ielts", "đánh giá rèn luyện", "rèn luyện"]),
    ("dang-ky-hoc-va-lich-hoc", ["đăng ký học", "thay đổi phòng học", "phòng học", "thời khóa biểu", "lịch học", "học phần", "tín chỉ", "lớp học"]),
    ("quy-che-quy-dinh", ["quy chế", "quy định", "quyết định", "hướng dẫn", "thủ tục", "biểu mẫu"]),
    ("tuyen-sinh-sau-dai-hoc", ["thạc sĩ", "tiến sĩ", "tuyển sinh", "trúng tuyển", "cao học"]),
]


def now_iso() -> str:
    return datetime.now(VN_TZ).isoformat(timespec="seconds")


class ConversionTimeoutError(TimeoutError):
    pass


@contextmanager
def timeout_guard(seconds: int, label: str = "conversion_timeout"):
    if not hasattr(signal, "SIGALRM") or seconds <= 0:
        yield
        return

    def _handler(signum: int, frame: Any) -> None:
        raise ConversionTimeoutError(label)

    prev_handler = signal.signal(signal.SIGALRM, _handler)
    prev_remaining = signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prev_handler)
        if prev_remaining > 0:
            signal.alarm(prev_remaining)


def normalize_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def clean_target_title(target_title: str) -> str:
    t = normalize_nfc(target_title).strip()
    if not t or len(t) < 6 or t.lower() in GENERIC_TITLES:
        return ""
    return t


def slugify(text: str, max_len: int = 72) -> str:
    if not text:
        return "untitled"
    text = text.replace("đ", "d").replace("Đ", "D")
    norm = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in norm if not unicodedata.combining(ch))
    ascii_text = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text.lower()).strip("-")
    ascii_text = re.sub(r"-{2,}", "-", ascii_text)
    if not ascii_text:
        return "untitled"
    return ascii_text[:max_len].rstrip("-")


def infer_topic_slug(raw_topic: str, source_title: str, target_title: str) -> str:
    combined = normalize_nfc(f"{raw_topic} {source_title} {target_title}").lower()
    for slug, keywords in TOPIC_RULES:
        if any(kw in combined for kw in keywords):
            return slug
    if raw_topic and raw_topic.strip():
        return slugify(raw_topic.strip(), max_len=36)
    return "hoc-vu-chung"


def infer_year(source_title: str, target_title: str, discovered_at: str) -> str:
    for field in (target_title, source_title):
        text = field or ""
        m_range = YEAR_RANGE_RE.search(text)
        if m_range:
            return m_range.group(1)
        years = YEAR_RE.findall(text)
        if years:
            return sorted(years)[-1]
    if discovered_at:
        m = YEAR_RE.search(discovered_at)
        if m:
            return m.group(1)
    return "unknown"


def extract_drive_info(url: str) -> tuple[str | None, str | None]:
    """Return (kind, file_id) where kind is drive_folder/drive_file/gdoc/gsheet/gslide or None."""
    if not url:
        return None, None
    m_folder = DRIVE_FOLDER_RE.search(url)
    if m_folder:
        return "drive_folder", m_folder.group(1)
    for kind, regex in (
        ("drive_file", DRIVE_FILE_RE),
        ("drive_file", DRIVE_OPEN_RE),
        ("gdoc", GDOCS_RE),
        ("gsheet", GSHEETS_RE),
        ("gslide", GSLIDES_RE),
    ):
        m = regex.search(url)
        if m:
            return kind, m.group(1)
    parsed = urlparse(url)
    if "drive.google.com" in parsed.netloc:
        qs = parse_qs(parsed.query)
        if "id" in qs and qs["id"]:
            return "drive_file", qs["id"][0]
    return None, None


def make_doc_id(target_url: str, drive_id: str | None) -> str:
    key = f"gdrive:{drive_id}" if drive_id else target_url.strip()
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def build_download_url(target_url: str) -> tuple[str, str | None, str | None]:
    kind, fid = extract_drive_info(target_url)
    if kind == "drive_folder" and fid:
        return target_url, kind, fid
    if kind == "drive_file" and fid:
        return f"https://drive.google.com/uc?export=download&id={fid}", kind, fid
    if kind == "gdoc" and fid:
        return f"https://docs.google.com/document/d/{fid}/export?format=docx", kind, fid
    if kind == "gsheet" and fid:
        return f"https://docs.google.com/spreadsheets/d/{fid}/export?format=xlsx", kind, fid
    if kind == "gslide" and fid:
        return f"https://docs.google.com/presentation/d/{fid}/export/pdf", kind, fid
    return target_url, None, None


def detect_file_type(data: bytes, content_type: str, url: str) -> str:
    ct = (content_type or "").lower()
    head = data[:16]
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
            if any(n.startswith("word/") for n in names):
                return "docx"
            if any(n.startswith("xl/") for n in names):
                return "xlsx"
            if any(n.startswith("ppt/") for n in names):
                return "pptx"
        except Exception:
            if "wordprocessingml" in ct or url.lower().endswith(".docx"):
                return "docx"
            if "spreadsheetml" in ct or url.lower().endswith(".xlsx"):
                return "xlsx"
        return "zip"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "doc"
    if "text/html" in ct or data.lstrip()[:20].lower().startswith((b"<!doctype html", b"<html")):
        return "html"
    if "text/plain" in ct or "text/csv" in ct:
        return "text"
    ext = Path(urlparse(url).path).suffix.lower().lstrip(".")
    return ext or "unknown"


def is_garbage_ocr_text(text: str) -> tuple[bool, str]:
    """Detect scanned PDFs with broken English OCR layer (low Vietnamese diacritics + mixed-symbol garbage)."""
    norm = normalize_nfc(text)
    alpha_chars = [ch for ch in norm if ch.isalpha()]
    if len(alpha_chars) < 40:
        return True, "low_text_length"
    vi_chars = sum(1 for ch in alpha_chars if ch in VI_ACCENTED_CHARS)
    vi_ratio = vi_chars / len(alpha_chars)
    tokens = re.findall(r"\S+", norm)
    garbage_tokens = [tok for tok in tokens if OCR_GARBAGE_TOKEN_RE.search(tok)]
    garbage_ratio = (len(garbage_tokens) / len(tokens)) if tokens else 0.0
    if vi_ratio < 0.02 and (len(garbage_tokens) >= 5 or garbage_ratio >= 0.03):
        return True, f"garbage_ocr_layer(vi_ratio={vi_ratio:.4f},garbage={len(garbage_tokens)}/{len(tokens)})"
    return False, ""


def download_with_retries(
    session: Any,
    url: str,
    max_retries: int = 3,
    timeout: int = 60,
) -> tuple[bytes, str, str]:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = session.get(url, timeout=timeout, allow_redirects=True)
            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After", str(5 * attempt)))
                time.sleep(min(retry_after, 60))
                continue
            if resp.status_code >= 500:
                time.sleep(2 * attempt)
                continue
            resp.raise_for_status()

            content = resp.content
            ct = resp.headers.get("Content-Type", "")

            # Xử lý trang xác nhận virus scan của Google Drive cho file lớn
            if "drive.google.com" in resp.url and "text/html" in ct.lower():
                html = content.decode("utf-8", errors="ignore")
                confirm_m = re.search(r'name="confirm"\s+value="([^"]+)"', html)
                uuid_m = re.search(r'name="uuid"\s+value="([^"]+)"', html)
                id_m = re.search(r'name="id"\s+value="([^"]+)"', html)
                if confirm_m and id_m:
                    params = {"id": id_m.group(1), "export": "download", "confirm": confirm_m.group(1)}
                    if uuid_m:
                        params["uuid"] = uuid_m.group(1)
                    resp2 = session.get(
                        "https://drive.usercontent.google.com/download",
                        params=params,
                        timeout=timeout,
                        allow_redirects=True,
                    )
                    resp2.raise_for_status()
                    return resp2.content, resp2.headers.get("Content-Type", ""), resp2.url
            return content, ct, resp.url
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Download failed after {max_retries} attempts: {last_err}")


def set_docx_core_properties(docx_path: Path, meta: dict[str, Any]) -> None:
    from docx import Document

    doc = Document(str(docx_path))
    props = doc.core_properties
    effective_title = clean_target_title(meta.get("target_title", "")) or normalize_nfc(meta.get("source_title", ""))
    props.title = effective_title[:250]
    props.subject = (meta.get("topic_slug", "") or "")[:250]
    props.keywords = ", ".join(
        filter(
            None,
            [
                meta.get("topic", ""),
                meta.get("topic_slug", ""),
                meta.get("year", ""),
                meta.get("link_type", ""),
                meta.get("doc_id", ""),
            ],
        )
    )[:250]
    comments_json = json.dumps(
        {
            "doc_id": meta.get("doc_id"),
            "target_url": meta.get("target_url"),
            "discovered_at": meta.get("discovered_at"),
        },
        ensure_ascii=False,
    )
    if len(comments_json) > 250:
        comments_json = f"doc_id={meta.get('doc_id', '')}; discovered_at={meta.get('discovered_at', '')}"[:250]
    props.comments = comments_json
    doc.save(str(docx_path))


def prepend_metadata_table(docx_path: Path, meta: dict[str, Any]) -> None:
    """Insert a compact metadata table at the top of an existing DOCX (pdf2docx, direct_docx, xlsx, etc.)."""
    from docx import Document

    doc = Document(str(docx_path))
    body = doc.element.body
    meta_rows = [
        ("Mã tài liệu (doc_id)", meta.get("doc_id", "")),
        ("Chủ đề", f"{meta.get('topic', '')} ({meta.get('topic_slug', '')})"),
        ("Năm", meta.get("year", "")),
        ("Trang nguồn", meta.get("source_page_url", "")),
        ("Tiêu đề trang nguồn", normalize_nfc(meta.get("source_title", ""))),
        ("URL tài liệu gốc", meta.get("target_url", "")),
        ("Thời điểm phát hiện", meta.get("discovered_at", "")),
    ]
    tbl = doc.add_table(rows=0, cols=2)
    for k, v in meta_rows:
        row = tbl.add_row().cells
        row[0].text = k
        row[1].text = str(v or "")
    spacer = doc.add_paragraph("")
    # Move spacer and table to the very top of body
    body.insert(0, spacer._p)
    body.insert(0, tbl._tbl)
    doc.save(str(docx_path))
    set_docx_core_properties(docx_path, meta)


def write_text_to_docx(docx_path: Path, title: str, meta: dict[str, Any], paragraphs: list[str]) -> None:
    from docx import Document

    doc = Document()
    doc.add_heading(normalize_nfc(title) or "Tài liệu học vụ Đại học Thăng Long", level=1)

    table = doc.add_table(rows=0, cols=2)
    meta_rows = [
        ("Mã tài liệu (doc_id)", meta.get("doc_id", "")),
        ("Chủ đề", f"{meta.get('topic', '')} ({meta.get('topic_slug', '')})"),
        ("Năm", meta.get("year", "")),
        ("Trang nguồn", meta.get("source_page_url", "")),
        ("Tiêu đề trang nguồn", normalize_nfc(meta.get("source_title", ""))),
        ("URL tài liệu gốc", meta.get("target_url", "")),
        ("Thời điểm phát hiện", meta.get("discovered_at", "")),
    ]
    for k, v in meta_rows:
        row = table.add_row().cells
        row[0].text = k
        row[1].text = str(v or "")

    doc.add_paragraph("")
    for p in paragraphs:
        cleaned = normalize_nfc(p).strip()
        if cleaned:
            doc.add_paragraph(cleaned)

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(docx_path))
    set_docx_core_properties(docx_path, meta)


def _patch_pymupdf_for_pdf2docx() -> None:
    """Compatibility patch: pdf2docx 0.5.8 calls Rect.get_area(), removed in PyMuPDF >= 1.24."""
    try:
        import fitz

        if not hasattr(fitz.Rect, "get_area"):
            fitz.Rect.get_area = lambda self: 0.0 if (self.is_empty or self.is_infinite) else float(self.width * self.height)
    except Exception:
        pass


def convert_pdf_to_docx(pdf_path: Path, docx_path: Path, meta: dict[str, Any]) -> tuple[str, str]:
    """Return (status, extraction_method). Marks needs_ocr if PDF has almost no text or garbage OCR layer."""
    extracted_text = ""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(pdf_path))
        pages_text = [normalize_nfc(page.extract_text() or "").strip() for page in reader.pages]
        extracted_text = "\n\n".join(t for t in pages_text if t)
    except Exception:
        extracted_text = ""

    is_bad_ocr, bad_reason = is_garbage_ocr_text(extracted_text)

    # Thử pdf2docx để giữ bố cục/bảng tốt nhất (giới hạn 60s để tránh treo)
    _patch_pymupdf_for_pdf2docx()
    try:
        from pdf2docx import Converter

        docx_path.parent.mkdir(parents=True, exist_ok=True)
        with timeout_guard(60, "pdf2docx_timeout_60s"):
            cv = Converter(str(pdf_path))
            try:
                cv.convert(str(docx_path))
            finally:
                cv.close()
        prepend_metadata_table(docx_path, meta)
        # Tránh vượt giới hạn 100MB của GitHub khi pdf2docx nhúng ảnh quá nặng
        if docx_path.exists() and docx_path.stat().st_size > 45 * 1024 * 1024:
            print(
                f"[WARN] pdf2docx output too large ({docx_path.stat().st_size / 1048576:.1f} MB) for {meta.get('doc_id')}, falling back to pypdf_text",
                file=sys.stderr,
            )
            docx_path.unlink(missing_ok=True)
            raise RuntimeError("pdf2docx_exceeded_45mb_limit")
        if is_bad_ocr:
            return "needs_ocr", f"pdf2docx_{bad_reason}"
        return "ok", "pdf2docx"
    except Exception as exc:
        print(f"[WARN] pdf2docx failed for {meta.get('doc_id')}: {exc}", file=sys.stderr)

    # Fallback sang trích text bằng pypdf -> python-docx
    effective_title = clean_target_title(meta.get("target_title", "")) or meta.get("source_title") or ""
    if is_bad_ocr:
        write_text_to_docx(
            docx_path,
            effective_title,
            meta,
            [
                f"[CẢNH BÁO: Tệp PDF gốc có thể là bản scan dạng ảnh hoặc lớp OCR lỗi ({bad_reason}). Cần chạy OCR tiếng Việt từ tệp gốc.]"
            ],
        )
        return "needs_ocr", f"pypdf_{bad_reason}"

    # Tách đoạn theo dòng hợp lý (không dồn cả tệp vào 1 đoạn)
    paragraphs = [ln.strip() for ln in extracted_text.splitlines() if ln.strip()]
    write_text_to_docx(
        docx_path,
        effective_title,
        meta,
        paragraphs,
    )
    return "ok", "pypdf_text"


def convert_xlsx_to_docx(xlsx_path: Path, docx_path: Path, meta: dict[str, Any]) -> tuple[str, str]:
    import openpyxl
    from docx import Document

    wb = openpyxl.load_workbook(str(xlsx_path), read_only=True, data_only=True)
    try:
        doc = Document()
        effective_title = clean_target_title(meta.get("target_title", "")) or meta.get("source_title") or "Bảng dữ liệu"
        doc.add_heading(normalize_nfc(effective_title), level=1)
        used_compact_text = False

        for name in wb.sheetnames:
            ws = wb[name]
            doc.add_heading(f"Sheet: {name}", level=2)
            cleaned_rows: list[list[str]] = []
            max_cols = 0
            for raw_row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else normalize_nfc(str(v)).strip() for v in raw_row]
                # Cắt các cột rỗng ở cuối dòng
                while vals and vals[-1] == "":
                    vals.pop()
                cleaned_rows.append(vals)
                if len(vals) > max_cols:
                    max_cols = len(vals)

            # Cắt bỏ các dòng hoàn toàn rỗng ở cuối sheet
            while cleaned_rows and not cleaned_rows[-1]:
                cleaned_rows.pop()

            if not cleaned_rows or max_cols == 0:
                continue

            if len(cleaned_rows) > 200 or max_cols > 15:
                used_compact_text = True
                for r_vals in cleaned_rows:
                    if not r_vals:
                        continue
                    line = " | ".join(r_vals)
                    if line.strip():
                        doc.add_paragraph(line)
            else:
                table = doc.add_table(rows=len(cleaned_rows), cols=max_cols)
                for r_idx, r_vals in enumerate(cleaned_rows):
                    for c_idx, val in enumerate(r_vals):
                        if val:
                            table.cell(r_idx, c_idx).text = val

        docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(docx_path))
    finally:
        wb.close()

    prepend_metadata_table(docx_path, meta)
    return "ok", ("openpyxl_compact_text" if used_compact_text else "openpyxl_to_docx")


def convert_doc_with_soffice(doc_path: Path, docx_path: Path, meta: dict[str, Any]) -> tuple[str, str]:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return "failed", "missing_libreoffice_for_legacy_doc"
    out_dir = docx_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [soffice, "--headless", "--convert-to", "docx", "--outdir", str(out_dir), str(doc_path)],
        check=True,
        capture_output=True,
        timeout=80,
    )
    converted = out_dir / f"{doc_path.stem}.docx"
    if converted != docx_path and converted.exists():
        converted.replace(docx_path)
    prepend_metadata_table(docx_path, meta)
    return "ok", "libreoffice_doc"


def convert_html_to_docx(data: bytes, docx_path: Path, meta: dict[str, Any]) -> tuple[str, str]:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(data.decode("utf-8", errors="replace"), "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    lines = [normalize_nfc(ln).strip() for ln in soup.get_text("\n").splitlines() if ln.strip()]
    if not lines:
        return "failed", "empty_html"
    effective_title = clean_target_title(meta.get("target_title", "")) or meta.get("source_title") or ""
    write_text_to_docx(
        docx_path,
        effective_title,
        meta,
        lines,
    )
    return "ok", "html_bs4"


def load_csv_records(csv_path: Path, include_pages: bool) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            link_type = (row.get("link_type") or "").strip().lower()
            target_url = (row.get("target_url") or "").strip()
            if not target_url:
                continue
            if link_type == "page" and not include_pages:
                continue
            if (row.get("check_status") or "").strip().lower() not in ("ok", ""):
                continue

            kind, fid = extract_drive_info(target_url)
            doc_id = make_doc_id(target_url, fid)

            if doc_id not in grouped:
                source_title = normalize_nfc(row.get("source_title") or "").strip()
                target_title = normalize_nfc(row.get("target_title") or "").strip()
                raw_topic = normalize_nfc(row.get("topic") or "").strip()
                discovered_at = (row.get("discovered_at") or "").strip()
                topic_slug = infer_topic_slug(raw_topic, source_title, target_title)
                year = infer_year(source_title, target_title, discovered_at)
                title_for_slug = clean_target_title(target_title) or source_title or doc_id
                file_stem = f"{doc_id}__{slugify(title_for_slug, max_len=64)}"
                rel_docx = Path("docs") / topic_slug / year / f"{file_stem}.docx"
                rel_meta = Path("docs") / topic_slug / year / f"{file_stem}.meta.json"

                grouped[doc_id] = {
                    "doc_id": doc_id,
                    "drive_kind": kind or "",
                    "drive_file_id": fid or "",
                    "target_url": target_url,
                    "target_title": target_title,
                    "source_page_url": (row.get("source_page_url") or "").strip(),
                    "source_title": source_title,
                    "source_pages": [
                        {
                            "source_page_url": (row.get("source_page_url") or "").strip(),
                            "source_title": source_title,
                        }
                    ],
                    "link_type": link_type or "document",
                    "topic": raw_topic,
                    "topic_slug": topic_slug,
                    "year": year,
                    "discovered_at": discovered_at,
                    "docx_path": rel_docx.as_posix(),
                    "meta_path": rel_meta.as_posix(),
                }
            else:
                existing = grouped[doc_id]
                sp = (row.get("source_page_url") or "").strip()
                st = normalize_nfc(row.get("source_title") or "").strip()
                if sp and not any(x["source_page_url"] == sp for x in existing["source_pages"]):
                    existing["source_pages"].append({"source_page_url": sp, "source_title": st})
                if not clean_target_title(existing["target_title"]) and clean_target_title(row.get("target_title") or ""):
                    existing["target_title"] = normalize_nfc(row.get("target_title") or "").strip()
    return list(grouped.values())


def write_indices(repo_dir: Path, records: list[dict[str, Any]], checkpoint: dict[str, Any]) -> None:
    meta_dir = repo_dir / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)
    index_csv = meta_dir / "documents_index.csv"
    index_jsonl = meta_dir / "documents_index.jsonl"

    fields = [
        "doc_id",
        "docx_path",
        "meta_path",
        "topic_slug",
        "topic",
        "year",
        "link_type",
        "source_title",
        "target_title",
        "source_page_url",
        "target_url",
        "drive_file_id",
        "discovered_at",
        "status",
        "extraction_method",
        "error",
        "converted_at",
    ]

    with index_csv.open("w", encoding="utf-8-sig", newline="") as fcsv, index_jsonl.open(
        "w", encoding="utf-8"
    ) as fjsonl:
        writer = csv.DictWriter(fcsv, fieldnames=fields)
        writer.writeheader()
        for rec in records:
            st = checkpoint.get(rec["doc_id"], {})
            merged = {
                **rec,
                "status": st.get("status", "pending"),
                "extraction_method": st.get("extraction_method", ""),
                "error": st.get("error", ""),
                "converted_at": st.get("converted_at", ""),
            }
            writer.writerow({k: merged.get(k, "") for k in fields})
            fjsonl.write(json.dumps(merged, ensure_ascii=False) + "\n")


def verify_git_synced(repo_dir: Path, branch: str = "main") -> bool:
    """Verify local HEAD has no unpushed commits relative to origin/<branch>."""
    subprocess.run(["git", "fetch", "origin", branch], cwd=repo_dir, check=True, capture_output=True)
    res = subprocess.run(
        ["git", "rev-list", "--count", f"origin/{branch}..HEAD"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
        text=True,
    )
    unpushed = int((res.stdout or "0").strip() or "0")
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
        text=True,
    )
    return unpushed == 0 and not status.stdout.strip()


def git_commit_and_push(repo_dir: Path, message: str, branch: str = "main") -> None:
    subprocess.run(["git", "add", "-A", "docs", "metadata", "README.md", "scripts", "requirements.txt"], cwd=repo_dir, check=False)
    diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo_dir)
    if diff.returncode == 0:
        return
    subprocess.run(["git", "commit", "-m", message], cwd=repo_dir, check=True)
    subprocess.run(["git", "push", "origin", branch], cwd=repo_dir, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Tải link từ CSV Thăng Long, chuyển sang DOCX kèm metadata và đẩy Git.")
    parser.add_argument("--csv", required=True, help="Đường dẫn tới file thanglong-links.csv")
    parser.add_argument("--repo-dir", default=".", help="Thư mục gốc repo git data_thang_long")
    parser.add_argument("--include-pages", action="store_true", help="Tải và chuyển cả các dòng link_type=page")
    parser.add_argument("--limit", type=int, default=0, help="Giới hạn số tài liệu xử lý trong lượt chạy (0 = tất cả)")
    parser.add_argument("--delay", type=float, default=1.5, help="Số giây nghỉ giữa mỗi lần tải (mặc định 1.5s)")
    parser.add_argument("--push-git", action="store_true", help="Tự động git commit & push sau mỗi lô")
    parser.add_argument("--batch-size", type=int, default=50, help="Số tài liệu mỗi lô commit/push")
    parser.add_argument("--branch", default="main", help="Nhánh Git để push (mặc định main)")
    parser.add_argument(
        "--cleanup-local",
        action="store_true",
        help="Xóa sạch toàn bộ thư mục repo local và cache sau khi xác nhận đã push hết lên GitHub (chỉ chạy cùng --push-git)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra CSV và sinh bản kế hoạch index, không tải file")
    args = parser.parse_args()

    csv_path = Path(args.csv).resolve()
    repo_dir = Path(args.repo_dir).resolve()
    state_dir = repo_dir / ".state"
    tmp_dir = state_dir / "raw_cache"
    ckpt_path = state_dir / "download_checkpoint.json"

    if not csv_path.exists():
        print(f"[ERROR] Không tìm thấy file CSV: {csv_path}", file=sys.stderr)
        return 1

    records = load_csv_records(csv_path, include_pages=args.include_pages)
    print(f"[INFO] Đọc được {len(records)} tài liệu duy nhất từ {csv_path.name}")

    state_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    checkpoint: dict[str, Any] = {}
    if ckpt_path.exists():
        checkpoint = json.loads(ckpt_path.read_text(encoding="utf-8"))

    # Lưu bản sao CSV nguồn vào metadata/
    (repo_dir / "metadata").mkdir(parents=True, exist_ok=True)
    shutil.copy2(csv_path, repo_dir / "metadata" / "source_links.csv")

    if args.dry_run:
        write_indices(repo_dir, records, checkpoint)
        print(f"[DRY-RUN] Đã tạo metadata/documents_index.csv và .jsonl với {len(records)} bản ghi.")
        return 0

    try:
        import requests
    except ImportError:
        print("[ERROR] Thiếu thư viện 'requests'. Hãy chạy: pip install -r requirements.txt", file=sys.stderr)
        return 1

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; ThangLongDocxSync/1.0)"})

    processed_in_run = 0
    since_last_push = 0

    for rec in records:
        doc_id = rec["doc_id"]
        docx_path = repo_dir / rec["docx_path"]
        meta_path = repo_dir / rec["meta_path"]

        prev = checkpoint.get(doc_id)
        if prev:
            prev_status = prev.get("status")
            if prev_status in ("ok", "needs_ocr") and docx_path.exists() and meta_path.exists():
                continue
            if prev_status in ("unsupported_gdrive_folder", "broken_source_localhost_url"):
                continue

        if args.limit and processed_in_run >= args.limit:
            break

        dl_url, _, _ = build_download_url(rec["target_url"])
        status = "failed"
        method = ""
        error_msg = ""
        converted_at = now_iso()

        parsed_target = urlparse(rec["target_url"])
        if rec["drive_kind"] == "drive_folder":
            status = "unsupported_gdrive_folder"
            method = "gdrive_folder_skipped"
            error_msg = "URL là thư mục Google Drive (không phải tệp đơn lẻ), không chuyển vỏ HTML sang DOCX."
        elif parsed_target.hostname in ("localhost", "127.0.0.1"):
            status = "broken_source_localhost_url"
            method = "localhost_url_skipped"
            error_msg = f"URL nguồn trỏ tới {parsed_target.netloc} không truy cập công khai được."
        else:
            try:
                data, content_type, final_url = download_with_retries(session, dl_url)
                ftype = detect_file_type(data, content_type, final_url)
                meta_payload = {
                    **rec,
                    "download_url": dl_url,
                    "final_url": final_url,
                    "detected_type": ftype,
                    "converted_at": converted_at,
                }

                if ftype == "html" and rec["drive_kind"]:
                    status = "blocked"
                    method = "gdrive_html_response"
                    error_msg = "Google Drive trả về trang HTML (có thể yêu cầu quyền truy cập hoặc file không tồn tại)."
                elif ftype == "docx":
                    docx_path.parent.mkdir(parents=True, exist_ok=True)
                    docx_path.write_bytes(data)
                    prepend_metadata_table(docx_path, meta_payload)
                    status, method = "ok", "direct_docx"
                elif ftype == "pdf":
                    raw_pdf = tmp_dir / f"{doc_id}.pdf"
                    raw_pdf.write_bytes(data)
                    try:
                        with timeout_guard(90, "conversion_timeout_90s"):
                            status, method = convert_pdf_to_docx(raw_pdf, docx_path, meta_payload)
                    finally:
                        raw_pdf.unlink(missing_ok=True)
                elif ftype == "xlsx":
                    raw_xlsx = tmp_dir / f"{doc_id}.xlsx"
                    raw_xlsx.write_bytes(data)
                    try:
                        with timeout_guard(90, "conversion_timeout_90s"):
                            status, method = convert_xlsx_to_docx(raw_xlsx, docx_path, meta_payload)
                    finally:
                        raw_xlsx.unlink(missing_ok=True)
                elif ftype == "doc":
                    raw_doc = tmp_dir / f"{doc_id}.doc"
                    raw_doc.write_bytes(data)
                    try:
                        with timeout_guard(90, "conversion_timeout_90s"):
                            status, method = convert_doc_with_soffice(raw_doc, docx_path, meta_payload)
                    finally:
                        raw_doc.unlink(missing_ok=True)
                elif ftype == "html":
                    status, method = convert_html_to_docx(data, docx_path, meta_payload)
                elif ftype == "text":
                    text_lines = data.decode("utf-8", errors="replace").splitlines()
                    effective_title = clean_target_title(rec["target_title"]) or rec["source_title"]
                    write_text_to_docx(docx_path, effective_title, meta_payload, text_lines)
                    status, method = "ok", "plain_text"
                else:
                    status = "unsupported"
                    method = f"unsupported_{ftype}"
                    error_msg = f"Định dạng chưa hỗ trợ chuyển sang DOCX: {ftype} ({content_type})"

                if status in ("ok", "needs_ocr"):
                    meta_path.parent.mkdir(parents=True, exist_ok=True)
                    meta_out = {**meta_payload, "status": status, "extraction_method": method, "error": error_msg}
                    meta_path.write_text(json.dumps(meta_out, ensure_ascii=False, indent=2), encoding="utf-8")
            except ConversionTimeoutError:
                status = "failed"
                method = "timeout"
                error_msg = "conversion_timeout_90s"
            except Exception as exc:
                status = "failed"
                error_msg = str(exc)

        checkpoint[doc_id] = {
            "status": status,
            "extraction_method": method,
            "error": error_msg,
            "converted_at": converted_at,
            "docx_path": rec["docx_path"],
        }
        ckpt_path.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")

        processed_in_run += 1
        since_last_push += 1
        print(f"[{processed_in_run}] {doc_id} -> {status} ({method}) | {rec['docx_path']}")

        if args.push_git and since_last_push >= args.batch_size:
            write_indices(repo_dir, records, checkpoint)
            git_commit_and_push(repo_dir, f"Sync batch ({processed_in_run} docs processed)", branch=args.branch)
            since_last_push = 0

        if args.delay > 0 and status not in ("unsupported_gdrive_folder", "broken_source_localhost_url"):
            time.sleep(args.delay)

    write_indices(repo_dir, records, checkpoint)
    if args.push_git:
        git_commit_and_push(repo_dir, f"Sync final batch ({processed_in_run} docs processed)", branch=args.branch)

    # Luôn dọn raw_cache tạm sau khi kết thúc
    shutil.rmtree(tmp_dir, ignore_errors=True)

    ok_cnt = sum(1 for v in checkpoint.values() if v.get("status") == "ok")
    ocr_cnt = sum(1 for v in checkpoint.values() if v.get("status") == "needs_ocr")
    err_cnt = sum(1 for v in checkpoint.values() if v.get("status") not in ("ok", "needs_ocr"))
    print(f"[DONE] Lượt này xử lý {processed_in_run} | Tổng checkpoint: ok={ok_cnt}, needs_ocr={ocr_cnt}, error/other={err_cnt}")

    if args.cleanup_local:
        if not args.push_git:
            print("[WARN] Bỏ qua --cleanup-local vì không bật --push-git (tránh mất dữ liệu chưa đẩy lên GitHub).")
        elif verify_git_synced(repo_dir, branch=args.branch):
            # Bảo vệ không xóa nhầm nếu repo_dir là thư mục gốc / hoặc $HOME
            home = Path.home().resolve()
            if repo_dir in (Path("/"), home) or repo_dir.parent == Path("/"):
                print(f"[WARN] Từ chối xóa thư mục nguy hiểm: {repo_dir}")
            else:
                os.chdir("/")
                shutil.rmtree(repo_dir)
                print(f"[CLEANUP] Đã xác nhận push đủ lên origin/{args.branch} và xóa sạch thư mục local: {repo_dir}")
        else:
            print("[WARN] Chưa xóa local vì phát hiện còn commit hoặc thay đổi chưa đẩy lên GitHub.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
