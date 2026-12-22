#!/usr/bin/env python3
"""
Tách chunk phục vụ hệ thống RAG tư vấn học vụ Đại học Thăng Long
từ kho tài liệu DOCX + metadata trong repo `doduy1911/data_thang_long`.

Đặc điểm thiết kế (chạy thuần Python chuẩn, không tốn token AI, không cần cài thư viện ngoài):
1. Chỉ đọc các tài liệu đạt QA (`status == "ok"` trong `metadata/documents_index.jsonl`).
2. Tự động nhận diện & loại bảng metadata 7 dòng ở đầu trang `.docx` (lấy metadata chuẩn từ `.meta.json`).
3. Chuẩn hóa Unicode NFC (khắc phục các tệp còn dấu tổ hợp NFD) và lọc ký tự điều khiển.
4. Khử trùng theo `content_sha256` (gộp `source_pages` / `duplicate_doc_ids` vào metadata chunk).
5. Chia chunk theo cấu trúc thực tế của 3 nhóm tài liệu:
   - Thông báo ngắn/trung bình (<= 800 token): giữ nguyên 1 chunk (`full_notice`).
   - Văn bản dài (Quy chế, Quyết định, CTĐT): tách theo Chương -> Mục -> Điều -> Khoản
     với kích thước mục tiêu 450-700 token, overlap 80-120 token CHỈ trong cùng mục.
     Hỗ trợ xuất `parents.jsonl` (Parent-Child RAG).
   - Bảng biểu (`w:tbl`): không bao giờ cắt ngang dòng; render Markdown table (hoặc dạng
     `Cột: Giá trị` với bảng quá rộng), tách bảng lớn theo nhóm dòng và lặp lại dòng tiêu đề
     cột ở đầu mỗi chunk.
6. Ghép tiền tố ngữ cảnh (`embedding_text`) + rút trích metadata học vụ bằng regex
   (`academic_year`, `cohorts`, `document_number`) sẵn sàng nạp vào Vector DB + BM25.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
P_TAG = f"{W_NS}p"
TBL_TAG = f"{W_NS}tbl"
TR_TAG = f"{W_NS}tr"
TC_TAG = f"{W_NS}tc"
T_TAG = f"{W_NS}t"
BR_TAG = f"{W_NS}br"
TAB_TAG = f"{W_NS}tab"
PPR_TAG = f"{W_NS}pPr"
PSTYLE_TAG = f"{W_NS}pStyle"
VAL_ATTR = f"{W_NS}val"
TCPR_TAG = f"{W_NS}tcPr"
VMERGE_TAG = f"{W_NS}vMerge"
GRIDSPAN_TAG = f"{W_NS}gridSpan"

CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
MULTI_NL_RE = re.compile(r"\n{3,}")

# Nhận diện bảng metadata 7 dòng do sync_csv_to_docx_git.py chèn ở đầu file
META_TABLE_KEYS = {
    "mã tài liệu (doc_id)",
    "chủ đề",
    "năm",
    "trang nguồn",
    "tiêu đề trang nguồn",
    "url tài liệu gốc",
    "thời điểm phát hiện",
}

# Cấu trúc văn bản hành chính / đào tạo Việt Nam
CHAPTER_RE = re.compile(r"^(?:CHƯƠNG|PHẦN)\s+(?:[IVXLCDM]+|\d+)\b.*", re.IGNORECASE)
SECTION_RE = re.compile(r"^(?:Mục\s+\d+|[IVXLCDM]+\.\s+\S).*", re.IGNORECASE)
ARTICLE_RE = re.compile(r"^(?:Điều\s+\d+[\.:]?\s*.*)", re.IGNORECASE)
NUM_HEADING_RE = re.compile(r"^(\d+(?:\.\d+){0,2})[\.\)]\s+\S+")

# Rút trích metadata học vụ bằng regex (0 token AI)
ACADEMIC_YEAR_RE = re.compile(r"(?:năm\s*học\s*)?(20\d{2})\s*[-–—/]\s*(20\d{2})", re.IGNORECASE)
COHORT_K_RE = re.compile(r"\b(?:khóa|khoá|k)\s*[-:]?\s*(\d{2})\b", re.IGNORECASE)
DOC_NUM_RE = re.compile(
    r"\b(?:Số|Sổ)\s*[:.]?\s*([0-9]{1,5}\s*/\s*[A-ZĐÂĂÊÔƠƯa-z0-9\-]+)",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = CONTROL_RE.sub("", text)
    lines = [MULTI_SPACE_RE.sub(" ", ln).strip() for ln in text.split("\n")]
    out = "\n".join(lines)
    return MULTI_NL_RE.sub("\n\n", out).strip()


def estimate_tokens(text: str) -> int:
    """Ước lượng gần đúng số token cho tiếng Việt (~1 token ≈ 3.6 ký tự / 0.75 từ)."""
    if not text:
        return 0
    chars_est = len(text) / 3.6
    words_est = len(text.split()) * 1.35
    return max(1, int((chars_est + words_est) / 2))


def extract_paragraph_text(p_elem: ET.Element) -> str:
    parts: list[str] = []
    for node in p_elem.iter():
        if node.tag == T_TAG and node.text:
            parts.append(node.text)
        elif node.tag == BR_TAG:
            parts.append("\n")
        elif node.tag == TAB_TAG:
            parts.append(" ")
    return normalize_text("".join(parts))


def get_paragraph_style(p_elem: ET.Element) -> str:
    ppr = p_elem.find(PPR_TAG)
    if ppr is None:
        return ""
    pstyle = ppr.find(PSTYLE_TAG)
    if pstyle is None:
        return ""
    return (pstyle.attrib.get(VAL_ATTR) or "").strip()


def extract_table_rows(tbl_elem: ET.Element) -> list[list[str]]:
    """Đọc bảng Word, xử lý ô gộp dọc (vMerge) và ô gộp ngang (gridSpan)."""
    raw_rows: list[list[tuple[str, str | None, int]]] = []
    for tr in tbl_elem.findall(TR_TAG):
        row_cells: list[tuple[str, str | None, int]] = []
        for tc in tr.findall(TC_TAG):
            tcpr = tc.find(TCPR_TAG)
            vmerge_state: str | None = None
            span = 1
            if tcpr is not None:
                vm = tcpr.find(VMERGE_TAG)
                if vm is not None:
                    vmerge_state = vm.attrib.get(VAL_ATTR, "continue")
                gs = tcpr.find(GRIDSPAN_TAG)
                if gs is not None:
                    try:
                        span = max(1, int(gs.attrib.get(VAL_ATTR, "1")))
                    except ValueError:
                        span = 1
            paras = [extract_paragraph_text(p) for p in tc.findall(P_TAG)]
            cell_text = " / ".join(p for p in paras if p).replace("|", "\\|").strip()
            row_cells.append((cell_text, vmerge_state, span))
        if row_cells:
            raw_rows.append(row_cells)

    if not raw_rows:
        return []

    # Mở rộng gridSpan và kế thừa giá trị vMerge (ô gộp dọc) để không mất khóa dòng
    grid: list[list[str]] = []
    prev_expanded: list[str] = []
    for r_cells in raw_rows:
        expanded: list[str] = []
        col_idx = 0
        for text, vmerge_state, span in r_cells:
            val = text
            if vmerge_state == "continue" and not val and col_idx < len(prev_expanded):
                val = prev_expanded[col_idx]
            for _ in range(span):
                expanded.append(val)
                col_idx += 1
        if any(c.strip() for c in expanded):
            grid.append(expanded)
            prev_expanded = expanded

    if not grid:
        return []

    max_cols = max(len(r) for r in grid)
    norm_grid = [r + [""] * (max_cols - len(r)) for r in grid]
    # Bỏ các cột hoàn toàn trống
    non_empty_cols = [c for c in range(max_cols) if any(r[c].strip() for r in norm_grid)]
    if not non_empty_cols:
        return []
    return [[r[c] for c in non_empty_cols] for r in norm_grid]


def is_prepended_metadata_table(rows: list[list[str]]) -> bool:
    if not rows or len(rows) > 10 or len(rows[0]) != 2:
        return False
    first_col = {r[0].strip().lower() for r in rows if r and r[0]}
    return len(first_col & META_TABLE_KEYS) >= 4


def parse_docx_blocks(docx_path: Path, title_hint: str = "") -> list[dict[str, Any]]:
    """
    Đọc thân `.docx` đúng thứ tự tài liệu, tự động bỏ bảng metadata 7 dòng ở đầu
    (và dòng Heading 1 lặp lại tiêu đề ngay trước bảng metadata đó).
    Trả về danh sách block: {"type": "paragraph", "text": ..., "style": ...}
    hoặc {"type": "table", "rows": [[...], ...]}.
    """
    with zipfile.ZipFile(docx_path, "r") as zf:
        xml_bytes = zf.read("word/document.xml")

    root = ET.fromstring(xml_bytes)
    body = root.find(f"{W_NS}body")
    if body is None:
        return []

    raw_blocks: list[dict[str, Any]] = []
    for child in body:
        if child.tag == P_TAG:
            txt = extract_paragraph_text(child)
            if txt:
                raw_blocks.append(
                    {"type": "paragraph", "text": txt, "style": get_paragraph_style(child)}
                )
        elif child.tag == TBL_TAG:
            rows = extract_table_rows(child)
            if rows:
                raw_blocks.append({"type": "table", "rows": rows})

    # Bỏ bảng metadata 7 dòng đầu trang + heading tiêu đề ngay trước nó (nếu có)
    meta_idx: int | None = None
    for idx, blk in enumerate(raw_blocks[:4]):
        if blk["type"] == "table" and is_prepended_metadata_table(blk["rows"]):
            meta_idx = idx
            break

    if meta_idx is not None:
        drop_indices = {meta_idx}
        norm_hint = normalize_text(title_hint).lower()
        for prev_i in range(meta_idx):
            b = raw_blocks[prev_i]
            if b["type"] == "paragraph":
                low = b["text"].lower()
                if (
                    b["style"].lower() in ("heading1", "heading 1", "title")
                    or (norm_hint and (low == norm_hint or low in norm_hint or norm_hint in low))
                    or low.startswith("tài liệu học vụ")
                ):
                    drop_indices.add(prev_i)
        raw_blocks = [b for i, b in enumerate(raw_blocks) if i not in drop_indices]

    return raw_blocks


def detect_heading_level(text: str, style: str) -> int | None:
    """Trả về cấp heading (1, 2, 3) hoặc None nếu là đoạn văn thường."""
    if not text or len(text) > 220:
        return None
    st = (style or "").lower()
    if st in ("heading1", "heading 1", "title"):
        return 1
    if st in ("heading2", "heading 2"):
        return 2
    if st in ("heading3", "heading 3"):
        return 3
    if CHAPTER_RE.match(text):
        return 1
    if SECTION_RE.match(text) and len(text) <= 160:
        return 2
    if ARTICLE_RE.match(text) and len(text) <= 180:
        return 3
    if NUM_HEADING_RE.match(text) and len(text) <= 120 and not text.endswith("."):
        return 3
    return None


def render_table_markdown(headers: list[str], body_rows: list[list[str]]) -> str:
    clean_h = [h.strip() or f"Cột {i + 1}" for i, h in enumerate(headers)]
    sep = ["---"] * len(clean_h)
    lines = [
        "| " + " | ".join(clean_h) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for r in body_rows:
        padded = (r + [""] * len(clean_h))[: len(clean_h)]
        lines.append("| " + " | ".join(c.strip() for c in padded) + " |")
    return "\n".join(lines)


def render_table_kv(headers: list[str], body_rows: list[list[str]]) -> str:
    clean_h = [h.strip() or f"Cột {i + 1}" for i, h in enumerate(headers)]
    lines: list[str] = []
    for idx, r in enumerate(body_rows, start=1):
        pairs = []
        for col_name, val in zip(clean_h, r):
            v = val.strip()
            if v:
                pairs.append(f"{col_name}: {v}")
        if pairs:
            lines.append(f"- Dòng {idx}: " + " ; ".join(pairs))
    return "\n".join(lines)


def split_table_into_chunks(
    rows: list[list[str]],
    caption: str,
    max_tokens: int,
    rows_per_chunk: int,
) -> list[str]:
    if not rows:
        return []
    if len(rows) == 1:
        line = " | ".join(c.strip() for c in rows[0] if c.strip())
        return [f"{caption}\n{line}".strip()] if line else []

    headers = rows[0]
    body_rows = rows[1:]
    use_kv = len(headers) > 10
    render_fn = render_table_kv if use_kv else render_table_markdown

    full_md = render_fn(headers, body_rows)
    if caption:
        full_md = f"{caption}\n{full_md}"
    if estimate_tokens(full_md) <= max_tokens:
        return [full_md]

    chunks: list[str] = []
    start = 0
    n = len(body_rows)
    while start < n:
        end = min(n, start + rows_per_chunk)
        # Thu nhỏ nếu lô dòng vượt quá giới hạn token
        while end > start + 1:
            candidate = render_fn(headers, body_rows[start:end])
            if caption:
                candidate = f"{caption} (phần dòng {start + 1}–{end}/{n})\n{candidate}"
            if estimate_tokens(candidate) <= max_tokens:
                break
            end = start + max(1, (end - start) // 2)
        chunk_txt = render_fn(headers, body_rows[start:end])
        if caption:
            chunk_txt = f"{caption} (phần dòng {start + 1}–{end}/{n})\n{chunk_txt}"
        chunks.append(chunk_txt)
        start = end
    return chunks


def split_long_text_with_overlap(
    paragraphs: list[str],
    target_tokens: int,
    overlap_tokens: int,
) -> list[str]:
    """Tách danh sách đoạn trong CÙNG 1 mục thành các chunk có overlap, không cắt giữa từ."""
    units: list[str] = []
    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
        if estimate_tokens(p) <= target_tokens:
            units.append(p)
        else:
            # Tách đoạn quá dài theo dòng trước, rồi theo câu
            sub_lines = [ln.strip() for ln in p.split("\n") if ln.strip()]
            for ln in sub_lines:
                if estimate_tokens(ln) <= target_tokens:
                    units.append(ln)
                else:
                    sentences = re.split(r"(?<=[\.\!\?\;])\s+", ln)
                    buf = ""
                    for s in sentences:
                        if not s.strip():
                            continue
                        if buf and estimate_tokens(buf + " " + s) > target_tokens:
                            units.append(buf.strip())
                            buf = s
                        else:
                            buf = f"{buf} {s}".strip() if buf else s
                    if buf:
                        # Nếu vẫn quá dài (chuỗi không có dấu câu), cắt theo từ
                        if estimate_tokens(buf) > target_tokens:
                            words = buf.split()
                            step = max(50, int(target_tokens * 0.7))
                            for i in range(0, len(words), step):
                                units.append(" ".join(words[i : i + step]))
                        else:
                            units.append(buf)

    if not units:
        return []

    chunks: list[str] = []
    cur: list[str] = []
    cur_tok = 0

    for u in units:
        u_tok = estimate_tokens(u)
        if cur and cur_tok + u_tok > target_tokens:
            chunks.append("\n\n".join(cur))
            # Giữ phần overlap từ cuối chunk trước (chỉ trong cùng section)
            ov: list[str] = []
            ov_tok = 0
            for prev_u in reversed(cur):
                pt = estimate_tokens(prev_u)
                if ov and ov_tok + pt > overlap_tokens:
                    break
                ov.insert(0, prev_u)
                ov_tok += pt
                if ov_tok >= overlap_tokens:
                    break
            cur = ov + [u]
            cur_tok = sum(estimate_tokens(x) for x in cur)
        else:
            cur.append(u)
            cur_tok += u_tok

    if cur:
        chunks.append("\n\n".join(cur))
    return chunks


# Bỏ tiêu đề anchor rác khi dựng Contextual Header
GENERIC_TITLES = {
    "tại đây",
    "đây",
    "xem tại đây",
    "chi tiết tại đây",
    "link",
    "here",
    "legacy embedded document",
    "thang long university",
}


def pick_clean_title(rec: dict[str, Any]) -> str:
    for key in ("target_title", "source_title"):
        raw = normalize_text(rec.get(key) or "")
        cleaned = re.sub(r"\s*[-–—|]\s*Thang Long University\s*$", "", raw, flags=re.IGNORECASE).strip()
        if cleaned and len(cleaned) >= 6 and cleaned.lower() not in GENERIC_TITLES:
            return cleaned
    return normalize_text(rec.get("source_title") or rec.get("target_title") or rec.get("doc_id") or "")


def extract_academic_metadata(title: str, body_sample: str) -> dict[str, Any]:
    combined = f"{title}\n{body_sample[:3000]}"

    academic_years: list[str] = []
    for y1, y2 in ACADEMIC_YEAR_RE.findall(combined):
        if int(y2) == int(y1) + 1:
            ay = f"{y1}-{y2}"
            if ay not in academic_years:
                academic_years.append(ay)

    cohorts: list[str] = []
    for k_num in COHORT_K_RE.findall(combined):
        num = int(k_num)
        if 20 <= num <= 49:
            tag = f"K{num}"
            if tag not in cohorts:
                cohorts.append(tag)

    low = combined.lower()
    if "thạc sĩ" in low or "cao học" in low:
        cohorts.append("thac_si")
    if "tiến sĩ" in low or "nghiên cứu sinh" in low:
        cohorts.append("tien_si")
    if "đại học chính quy" in low or "hệ chính quy" in low:
        cohorts.append("dai_hoc_chinh_quy")

    doc_num_m = DOC_NUM_RE.search(body_sample[:1500])
    document_number = doc_num_m.group(1).replace(" ", "") if doc_num_m else ""

    return {
        "academic_year": academic_years[0] if academic_years else "",
        "academic_years_all": academic_years,
        "cohorts": cohorts,
        "document_number": document_number,
    }


def make_embedding_text(
    title: str,
    topic_slug: str,
    year: str,
    academic_year: str,
    heading_path: str,
    body_text: str,
) -> str:
    parts = [f"Tài liệu: {title}"]
    if topic_slug:
        parts.append(f"Chủ đề: {topic_slug}")
    if academic_year:
        parts.append(f"Năm học: {academic_year}")
    elif year and year != "unknown":
        parts.append(f"Năm: {year}")
    if heading_path:
        parts.append(f"Mục: {heading_path}")
    header = "[" + " | ".join(parts) + "]"
    return f"{header}\n\n{body_text}"


def build_chunks_for_document(
    rec: dict[str, Any],
    blocks: list[dict[str, Any]],
    short_doc_max_tokens: int,
    chunk_tokens: int,
    overlap_tokens: int,
    table_max_tokens: int,
    table_rows_per_chunk: int,
    parent_max_tokens: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    """
    Trả về (chunks, parents, normalized_full_body_for_hash).
    """
    doc_id = rec["doc_id"]
    title = pick_clean_title(rec)
    topic_slug = rec.get("topic_slug", "")
    year = str(rec.get("year", ""))

    # Dựng văn bản toàn bài để đo độ dài & tính hash khử trùng
    rendered_all: list[str] = []
    for blk in blocks:
        if blk["type"] == "paragraph":
            rendered_all.append(blk["text"])
        else:
            rows = blk["rows"]
            if len(rows) >= 2:
                fn = render_table_kv if len(rows[0]) > 10 else render_table_markdown
                rendered_all.append(fn(rows[0], rows[1:]))
            elif rows:
                rendered_all.append(" | ".join(rows[0]))
    full_body = normalize_text("\n\n".join(x for x in rendered_all if x))
    if not full_body:
        return [], [], ""

    acad = extract_academic_metadata(title, full_body)
    base_meta = {
        "doc_id": doc_id,
        "docx_path": rec.get("docx_path", ""),
        "topic_slug": topic_slug,
        "topic": rec.get("topic", ""),
        "year": year,
        "academic_year": acad["academic_year"],
        "cohorts": acad["cohorts"],
        "document_number": acad["document_number"],
        "link_type": rec.get("link_type", ""),
        "source_title": normalize_text(rec.get("source_title", "")),
        "target_title": normalize_text(rec.get("target_title", "")),
        "source_page_url": rec.get("source_page_url", ""),
        "target_url": rec.get("target_url", ""),
        "source_pages": rec.get("source_pages", []),
        "discovered_at": rec.get("discovered_at", ""),
        "extraction_method": rec.get("extraction_method", ""),
    }

    total_tokens = estimate_tokens(full_body)
    chunks: list[dict[str, Any]] = []
    parents: list[dict[str, Any]] = []

    # NHÓM 1: Thông báo ngắn / trung bình -> giữ nguyên 1 chunk duy nhất
    if total_tokens <= short_doc_max_tokens:
        parent_id = f"{doc_id}__p0"
        parents.append(
            {
                "parent_id": parent_id,
                **base_meta,
                "heading_path": title,
                "token_count": total_tokens,
                "text": full_body,
            }
        )
        chunks.append(
            {
                "chunk_id": f"{doc_id}__c0000",
                "parent_id": parent_id,
                "chunk_index": 0,
                "chunk_type": "full_notice",
                "heading_path": title,
                "token_count": total_tokens,
                **base_meta,
                "text": full_body,
                "embedding_text": make_embedding_text(
                    title, topic_slug, year, acad["academic_year"], "", full_body
                ),
            }
        )
        return chunks, parents, full_body

    # NHÓM 2 & 3: Văn bản dài & tài liệu nhiều bảng -> tách theo cấu trúc + bảng độc lập
    heading_stack: dict[int, str] = {}
    sections: list[dict[str, Any]] = []
    cur_section: dict[str, Any] = {"heading_path": "", "items": []}

    def current_heading_path() -> str:
        return " > ".join(heading_stack[k] for k in sorted(heading_stack) if heading_stack[k])

    for blk in blocks:
        if blk["type"] == "paragraph":
            lvl = detect_heading_level(blk["text"], blk.get("style", ""))
            if lvl is not None:
                if cur_section["items"]:
                    sections.append(cur_section)
                heading_stack[lvl] = blk["text"]
                for deeper in [k for k in list(heading_stack) if k > lvl]:
                    del heading_stack[deeper]
                cur_section = {
                    "heading_path": current_heading_path(),
                    "items": [blk],
                }
            else:
                cur_section["items"].append(blk)
        else:
            cur_section["items"].append(blk)

    if cur_section["items"]:
        sections.append(cur_section)

    chunk_idx = 0
    for sec_i, sec in enumerate(sections):
        hpath = sec["heading_path"]
        parent_id = f"{doc_id}__p{sec_i}"

        # Dựng nội dung Parent cho mục này (giới hạn parent_max_tokens)
        sec_text_parts: list[str] = []
        para_buf: list[str] = []
        last_para = ""

        def flush_paras() -> None:
            nonlocal chunk_idx, para_buf
            if not para_buf:
                return
            for piece in split_long_text_with_overlap(para_buf, chunk_tokens, overlap_tokens):
                tok = estimate_tokens(piece)
                chunks.append(
                    {
                        "chunk_id": f"{doc_id}__c{chunk_idx:04d}",
                        "parent_id": parent_id,
                        "chunk_index": chunk_idx,
                        "chunk_type": "section",
                        "heading_path": hpath,
                        "token_count": tok,
                        **base_meta,
                        "text": piece,
                        "embedding_text": make_embedding_text(
                            title, topic_slug, year, acad["academic_year"], hpath, piece
                        ),
                    }
                )
                chunk_idx += 1
            para_buf = []

        for item in sec["items"]:
            if item["type"] == "paragraph":
                para_buf.append(item["text"])
                sec_text_parts.append(item["text"])
                last_para = item["text"]
            else:
                if item["type"] == "table":
                    # Gộp bảng tiêu ngữ/header siêu ngắn (< 50 token, <= 3 dòng) vào luồng đoạn văn thay vì tách chunk riêng
                    rows = item["rows"]
                    if len(rows) <= 3:
                        flat_tbl = " | ".join(
                            " — ".join(c.strip() for c in r if c.strip()) for r in rows if any(c.strip() for c in r)
                        )
                        if estimate_tokens(flat_tbl) < 50:
                            para_buf.append(flat_tbl)
                            sec_text_parts.append(flat_tbl)
                            continue
                flush_paras()
                caption = last_para if (last_para and len(last_para) <= 180) else hpath
                tbl_chunks = split_table_into_chunks(
                    item["rows"],
                    caption=caption,
                    max_tokens=table_max_tokens,
                    rows_per_chunk=table_rows_per_chunk,
                )
                for t_piece in tbl_chunks:
                    tok = estimate_tokens(t_piece)
                    sec_text_parts.append(t_piece)
                    chunks.append(
                        {
                            "chunk_id": f"{doc_id}__c{chunk_idx:04d}",
                            "parent_id": parent_id,
                            "chunk_index": chunk_idx,
                            "chunk_type": "table",
                            "heading_path": hpath,
                            "token_count": tok,
                            **base_meta,
                            "text": t_piece,
                            "embedding_text": make_embedding_text(
                                title, topic_slug, year, acad["academic_year"], hpath, t_piece
                            ),
                        }
                    )
                    chunk_idx += 1
        flush_paras()

        parent_text = "\n\n".join(sec_text_parts)
        if estimate_tokens(parent_text) > parent_max_tokens:
            # Cắt gọn parent theo ký tự ước lượng nếu một Điều/Bảng quá khổng lồ
            parent_text = parent_text[: int(parent_max_tokens * 3.6)].rstrip() + " ..."
        parents.append(
            {
                "parent_id": parent_id,
                **base_meta,
                "heading_path": hpath or title,
                "token_count": estimate_tokens(parent_text),
                "text": parent_text,
            }
        )

    return chunks, parents, full_body


def load_index(repo_dir: Path, allowed_statuses: set[str]) -> list[dict[str, Any]]:
    jsonl_path = repo_dir / "metadata" / "documents_index.jsonl"
    csv_path = repo_dir / "metadata" / "documents_index.csv"
    records: list[dict[str, Any]] = []

    if jsonl_path.exists():
        with jsonl_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if (obj.get("status") or "").strip().lower() in allowed_statuses:
                    records.append(obj)
        return records

    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if (row.get("status") or "").strip().lower() in allowed_statuses:
                    records.append(dict(row))
        return records

    raise FileNotFoundError(f"Không tìm thấy metadata/documents_index.jsonl hoặc .csv trong {repo_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tách chunk RAG theo cấu trúc từ kho DOCX Đại học Thăng Long (thuần Python, 0 token AI)."
    )
    parser.add_argument("--repo-dir", default=".", help="Thư mục gốc repo data_thang_long")
    parser.add_argument("--out-dir", default="rag", help="Thư mục xuất chunks.jsonl / parents.jsonl (mặc định: rag)")
    parser.add_argument("--statuses", default="ok", help="Danh sách status được phép nạp (mặc định: ok)")
    parser.add_argument("--short-doc-max-tokens", type=int, default=800, help="Ngưỡng giữ nguyên 1 chunk cho thông báo ngắn")
    parser.add_argument("--chunk-tokens", type=int, default=600, help="Kích thước mục tiêu mỗi chunk văn bản dài")
    parser.add_argument("--overlap-tokens", type=int, default=100, help="Số token overlap trong cùng một mục")
    parser.add_argument("--table-max-tokens", type=int, default=600, help="Ngưỡng token tối đa mỗi chunk bảng")
    parser.add_argument("--table-rows-per-chunk", type=int, default=20, help="Số dòng tối đa mỗi chunk khi tách bảng lớn")
    parser.add_argument("--parent-max-tokens", type=int, default=1500, help="Giới hạn token tối đa cho mỗi parent section")
    parser.add_argument("--with-parents", action="store_true", help="Xuất thêm rag/parents.jsonl cho Parent-Child RAG")
    parser.add_argument("--no-dedup", action="store_true", help="Tắt khử trùng nội dung giữa các biểu mẫu đăng lại")
    parser.add_argument("--limit", type=int, default=0, help="Giới hạn số tài liệu xử lý (0 = tất cả)")
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir).resolve()
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = repo_dir / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    allowed_statuses = {s.strip().lower() for s in args.statuses.split(",") if s.strip()}
    records = load_index(repo_dir, allowed_statuses)
    if args.limit > 0:
        records = records[: args.limit]

    all_chunks: list[dict[str, Any]] = []
    all_parents: list[dict[str, Any]] = []
    hash_to_canonical: dict[str, dict[str, Any]] = {}
    stats = Counter()
    chunk_type_counts = Counter()
    token_lengths: list[int] = []

    for rec in records:
        docx_path = repo_dir / rec["docx_path"]
        meta_path = repo_dir / rec.get("meta_path", "")
        if not docx_path.exists():
            stats["missing_docx"] += 1
            continue

        # Bổ sung thông tin từ .meta.json (nếu có) để lấy đủ source_pages
        merged_rec = dict(rec)
        if meta_path.is_file():
            try:
                sidecar = json.loads(meta_path.read_text(encoding="utf-8"))
                for k in ("source_pages", "target_title", "source_title", "topic_slug", "year"):
                    if sidecar.get(k) and not merged_rec.get(k):
                        merged_rec[k] = sidecar[k]
            except Exception:
                pass

        try:
            blocks = parse_docx_blocks(
                docx_path,
                title_hint=merged_rec.get("target_title") or merged_rec.get("source_title") or "",
            )
            doc_chunks, doc_parents, full_body = build_chunks_for_document(
                merged_rec,
                blocks=blocks,
                short_doc_max_tokens=args.short_doc_max_tokens,
                chunk_tokens=args.chunk_tokens,
                overlap_tokens=args.overlap_tokens,
                table_max_tokens=args.table_max_tokens,
                table_rows_per_chunk=args.table_rows_per_chunk,
                parent_max_tokens=args.parent_max_tokens,
            )
        except Exception as exc:
            stats["parse_error"] += 1
            print(f"[WARN] Lỗi đọc {rec['doc_id']}: {exc}", file=sys.stderr)
            continue

        if not doc_chunks:
            stats["empty_body_skipped"] += 1
            continue

        content_hash = hashlib.sha256(full_body.encode("utf-8")).hexdigest()

        if not args.no_dedup and content_hash in hash_to_canonical:
            # Gộp thêm thông tin nguồn của bản sao vào bản chuẩn thay vì nhân đôi chunk
            canon = hash_to_canonical[content_hash]
            canon["duplicate_doc_ids"].append(merged_rec["doc_id"])
            sp_url = merged_rec.get("source_page_url", "")
            sp_title = merged_rec.get("source_title", "")
            if sp_url and not any(x.get("source_page_url") == sp_url for x in canon["extra_sources"]):
                canon["extra_sources"].append({"source_page_url": sp_url, "source_title": sp_title})
            stats["deduped_docs"] += 1
            continue

        canon_tracker = {
            "duplicate_doc_ids": [],
            "extra_sources": [],
            "chunks": doc_chunks,
        }
        hash_to_canonical[content_hash] = canon_tracker

        for ch in doc_chunks:
            ch["content_sha256"] = content_hash
            chunk_type_counts[ch["chunk_type"]] += 1
            token_lengths.append(ch["token_count"])
        all_chunks.extend(doc_chunks)
        all_parents.extend(doc_parents)
        stats["indexed_docs"] += 1

    # Gắn thông tin bản sao (nếu có) vào từng chunk của tài liệu chuẩn
    for tracker in hash_to_canonical.values():
        if tracker["duplicate_doc_ids"]:
            for ch in tracker["chunks"]:
                ch["duplicate_doc_ids"] = tracker["duplicate_doc_ids"]
                if tracker["extra_sources"]:
                    existing = list(ch.get("source_pages") or [])
                    seen_sp = {x.get("source_page_url") for x in existing}
                    for es in tracker["extra_sources"]:
                        if es["source_page_url"] not in seen_sp:
                            existing.append(es)
                            seen_sp.add(es["source_page_url"])
                    ch["source_pages"] = existing

    chunks_path = out_dir / "chunks.jsonl"
    with chunks_path.open("w", encoding="utf-8") as f:
        for ch in all_chunks:
            f.write(json.dumps(ch, ensure_ascii=False) + "\n")

    if args.with_parents:
        parents_path = out_dir / "parents.jsonl"
        with parents_path.open("w", encoding="utf-8") as f:
            for p in all_parents:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")

    sorted_toks = sorted(token_lengths)
    summary = {
        "input_records_matched_status": len(records),
        "indexed_docs": stats["indexed_docs"],
        "deduped_docs": stats["deduped_docs"],
        "empty_body_skipped": stats["empty_body_skipped"],
        "missing_docx": stats["missing_docx"],
        "parse_error": stats["parse_error"],
        "total_chunks": len(all_chunks),
        "total_parents": len(all_parents) if args.with_parents else 0,
        "chunks_by_type": dict(chunk_type_counts),
        "token_stats": {
            "min": sorted_toks[0] if sorted_toks else 0,
            "p50": int(statistics.median(sorted_toks)) if sorted_toks else 0,
            "p90": sorted_toks[int(0.9 * (len(sorted_toks) - 1))] if sorted_toks else 0,
            "max": sorted_toks[-1] if sorted_toks else 0,
            "total_tokens_est": sum(sorted_toks),
        },
        "params": {
            "statuses": sorted(allowed_statuses),
            "short_doc_max_tokens": args.short_doc_max_tokens,
            "chunk_tokens": args.chunk_tokens,
            "overlap_tokens": args.overlap_tokens,
            "table_max_tokens": args.table_max_tokens,
            "table_rows_per_chunk": args.table_rows_per_chunk,
            "dedup": not args.no_dedup,
            "with_parents": args.with_parents,
        },
    }
    summary_path = out_dir / "chunks_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"[DONE] Đã chunk {stats['indexed_docs']} tài liệu (khử trùng {stats['deduped_docs']}) -> "
        f"{len(all_chunks)} chunks ({dict(chunk_type_counts)}) | "
        f"p50={summary['token_stats']['p50']} tok, p90={summary['token_stats']['p90']} tok, max={summary['token_stats']['max']} tok"
    )
    print(f"[OUT]  {chunks_path}")
    if args.with_parents:
        print(f"[OUT]  {out_dir / 'parents.jsonl'}")
    print(f"[OUT]  {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
