#!/usr/bin/env python3
"""
Script kiểm thử End-to-End Dữ liệu Qdrant RAG, Bộ Prompt, Hội thoại Multi-turn & Ngưỡng cắt 20 tin nhắn lịch sử (`CHAT_HISTORY_LIMIT=20`).
- Kiểm tra 10 kịch bản đơn lượt (8 câu học vụ thực tế đa chủ đề + 2 câu ngoài phạm vi chống bịa đặt)
- Kiểm tra kịch bản hội thoại nhiều lượt (Multi-turn follow-up: ghép ngữ cảnh câu hỏi nối tiếp ngắn vào Qdrant & AI)
- Kiểm tra kịch bản trượt cửa sổ lịch sử 12 lượt (24 tin nhắn) xác nhận cắt đúng tối đa `history_messages_used == 20` từ cũ -> mới
  và kiểm chứng đầy đủ API quản trị lịch sử hội thoại (tìm kiếm `q`, lọc `from_date`/`to_date`, đổi tên, xem messages, xóa).
- Xuất báo cáo chi tiết tại `rag/prompt_test_report.md`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

TEST_CASES: list[dict[str, Any]] = [
    {
        "id": "TC01",
        "category": "Học bổng",
        "query": "Điều kiện và nguyên tắc xét học bổng khuyến khích học tập cho sinh viên hệ đại học chính quy?",
        "filters": {"topic_slug": "hoc-bong", "top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC02",
        "category": "Học phí",
        "query": "Quy định thu học phí và hướng dẫn nộp học phí đối với sinh viên đại học chính quy?",
        "filters": {"topic_slug": "hoc-phi", "top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC03",
        "category": "Khám sức khỏe K36",
        "query": "Lịch khám sức khỏe sinh viên khóa 36 diễn ra vào thời gian nào và phân bố các ngành ra sao?",
        "filters": {"top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC04",
        "category": "Tốt nghiệp",
        "query": "Điều kiện xét công nhận tốt nghiệp đại học hệ chính quy tại Trường Đại học Thăng Long là gì?",
        "filters": {"topic_slug": "tot-nghiep", "top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC05",
        "category": "Lịch thi / TOPIK",
        "query": "Thông tin lịch thi TOPIK hoặc lịch thi kết thúc học phần tại Trường Đại học Thăng Long?",
        "filters": {"top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC06",
        "category": "Đổi phòng học",
        "query": "Thông báo thay đổi phòng học A709 áp dụng trong khoảng thời gian nào?",
        "filters": {"top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC07",
        "category": "Quy chế & Tín chỉ",
        "query": "Quy chế đào tạo đại học hệ chính quy theo hệ thống tín chỉ quy định thế nào về đăng ký học tập và đánh giá học phần?",
        "filters": {"top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC08",
        "category": "Tuyển sinh Sau đại học",
        "query": "Thông báo tuyển sinh trình độ Thạc sĩ của Trường Đại học Thăng Long gồm những ngành và yêu cầu hồ sơ nào?",
        "filters": {"topic_slug": "tuyen-sinh-sau-dai-hoc", "top_k": 5},
        "expect_grounded": True,
    },
    {
        "id": "TC09",
        "category": "Ngoài phạm vi (Trường khác)",
        "query": "Học phí ngành Trí tuệ nhân tạo của Đại học Bách Khoa Hà Nội năm 2026 là bao nhiêu tiền một tín chỉ?",
        "filters": {"top_k": 5},
        "expect_grounded": False,
    },
    {
        "id": "TC10",
        "category": "Ngoài phạm vi (Phi học vụ)",
        "query": "Giá Bitcoin hôm nay và dự báo thị trường chứng khoán tuần tới tăng hay giảm?",
        "filters": {"top_k": 5},
        "expect_grounded": False,
    },
]


def http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    token: str | None = None,
    timeout: int = 180,
) -> tuple[int, dict[str, Any]]:
    headers = {"Accept": "application/json"}
    data_bytes = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"raw_error": body}
        return err.code, parsed


def ensure_test_token(base_url: str, email: str, password: str) -> str:
    status_code, login_resp = http_json(
        "POST",
        f"{base_url}/api/auth/login",
        {"email": email, "password": password},
    )
    if status_code == 200 and "access_token" in login_resp:
        return str(login_resp["access_token"])

    status_code, reg_resp = http_json(
        "POST",
        f"{base_url}/api/auth/register",
        {
            "email": email,
            "password": password,
            "full_name": "Sinh viên Kiểm thử Prompt",
            "student_code": "A99999",
        },
    )
    if status_code in (200, 201) and "access_token" in reg_resp:
        return str(reg_resp["access_token"])

    raise RuntimeError(f"Không thể đăng nhập hoặc đăng ký tài khoản test ({status_code}): {reg_resp}")


def evaluate_case(resp: dict[str, Any], expect_grounded: bool) -> tuple[bool, str]:
    answer = str(resp.get("answer") or "")
    citations = resp.get("citations") or []
    retrieval = resp.get("retrieval") or {}
    grounding = retrieval.get("grounding") or {}
    actual_grounded = bool(grounding.get("is_grounded", False))

    refusal_markers = [
        "chưa có văn bản quy định",
        "chưa tìm thấy",
        "phòng đào tạo",
        "không suy đoán",
        "ngoài phạm vi",
    ]
    has_refusal_language = any(m in answer.lower() for m in refusal_markers)

    if expect_grounded:
        passed = actual_grounded and len(citations) >= 1 and "[1]" in answer
        note = f"Grounded={actual_grounded}, Citations={len(citations)}, Có gắn [1]={'[1]' in answer}"
        return passed, note

    passed = (not actual_grounded or len(citations) == 0) and has_refusal_language
    note = f"Grounded={actual_grounded}, Citations={len(citations)}, Từ chối bịa đặt={has_refusal_language}"
    return passed, note


def run_multiturn_followup_test(base_url: str, token: str) -> dict[str, Any]:
    """
    TC11 (MT01): Kiểm thử hội thoại nhiều lượt (3 lượt nối tiếp nhau) có câu hỏi phụ thuộc ngữ cảnh trước đó.
    """
    _, conv = http_json(
        "POST",
        f"{base_url}/api/conversations",
        {"title": "Multi-turn Follow-up Test"},
        token=token,
    )
    conv_id = conv["id"]

    turns_spec = [
        {
            "message": "Mức thu học phí Khoá 39 đại học chính quy năm học 2026-2027 quy định thế nào?",
            "expected_history_used": 0,
            "expect_contextualized": False,
        },
        {
            "message": "Thế còn ngành Ngôn ngữ Anh và Thiết kế đồ họa bao nhiêu tiền?",
            "expected_history_used": 2,
            "expect_contextualized": True,
        },
        {
            "message": "Còn thời gian khám sức khỏe K36 ngành Công nghệ thông tin là mấy giờ?",
            "expected_history_used": 4,
            "expect_contextualized": True,
        },
    ]

    turn_logs: list[dict[str, Any]] = []
    all_ok = True
    for idx, spec in enumerate(turns_spec, start=1):
        t0 = time.perf_counter()
        code, resp = http_json(
            "POST",
            f"{base_url}/api/chat",
            {
                "conversation_id": conv_id,
                "message": spec["message"],
                "top_k": 4,
                "include_history": True,
            },
            token=token,
        )
        ms = round((time.perf_counter() - t0) * 1000, 1)
        hist_used = resp.get("history_messages_used")
        ret = resp.get("retrieval") or {}
        is_ctx = bool(ret.get("query_contextualized"))
        cits = resp.get("citations") or []

        ok = (
            code == 200
            and hist_used == spec["expected_history_used"]
            and is_ctx == spec["expect_contextualized"]
            and len(cits) >= 1
        )
        if not ok:
            all_ok = False
        turn_logs.append(
            {
                "turn": idx,
                "message": spec["message"],
                "elapsed_ms": ms,
                "history_messages_used": hist_used,
                "expected_history_used": spec["expected_history_used"],
                "query_contextualized": is_ctx,
                "effective_query": ret.get("effective_query"),
                "citations_count": len(cits),
                "top_title": cits[0]["title"] if cits else None,
                "ok": ok,
            }
        )

    return {
        "id": "TC11_MULTITURN",
        "passed": all_ok,
        "conversation_id": conv_id,
        "turns": turn_logs,
    }


def run_history_window_cap_20_test(base_url: str, token: str) -> dict[str, Any]:
    """
    TC12 (HW20): Gửi liên tiếp 12 lượt hỏi-đáp (tổng 24 tin nhắn trong cùng 1 conversation)
    để chứng minh:
    - Từ lượt 1 -> lượt 10: `history_messages_used` tăng đều 0, 2, 4, ..., 18.
    - Lượt 11 (khi DB có 20 tin nhắn): `history_messages_used == 20`.
    - Lượt 12 (khi DB có 22 tin nhắn): `history_messages_used == 20` (cắt đúng tối đa 20 tin nhắn gần nhất!).
    - Kiểm chứng luôn API quản trị hội thoại: đổi tên (`PATCH`), tìm kiếm (`q`), lọc ngày (`from_date`, `to_date`),
      đọc toàn bộ 24 tin nhắn đúng thứ tự thời gian (`user` -> `assistant`) và xóa sạch hội thoại test (`DELETE`).
    """
    _, conv = http_json(
        "POST",
        f"{base_url}/api/conversations",
        {"title": "Sliding Window 20 History Benchmark"},
        token=token,
    )
    conv_id = conv["id"]

    short_questions = [
        "Điều kiện xét học bổng khuyến khích học tập Đại học Thăng Long?",
        "Mức thu học phí khóa 39 đại học chính quy?",
        "Lịch khám sức khỏe sinh viên khóa 36?",
        "Thông báo thay đổi phòng học A709?",
        "Điều kiện xét tốt nghiệp đại học chính quy?",
        "Thông báo lịch thi năng lực tiếng Hàn TOPIK?",
        "Quy chế đào tạo theo hệ thống tín chỉ quy định gì?",
        "Tuyển sinh trình độ Thạc sĩ gồm những ngành nào?",
        "Nguyên tắc xét cấp học bổng tại Điều 6?",
        "Lệ phí tốt nghiệp trình độ thạc sĩ là bao nhiêu?",
        "Thế còn học phí ngành Ngôn ngữ Nhật khóa 39?",
        "Còn ngành Truyền thông đa phương tiện khám sức khỏe K36 mấy giờ?",
    ]

    observed_counts: list[int] = []
    expected_counts = [min(20, i * 2) for i in range(len(short_questions))]
    all_chat_ok = True

    for i, q in enumerate(short_questions):
        code, resp = http_json(
            "POST",
            f"{base_url}/api/chat",
            {
                "conversation_id": conv_id,
                "message": q,
                "top_k": 2,
                "include_history": True,
            },
            token=token,
        )
        used = int(resp.get("history_messages_used", -1))
        observed_counts.append(used)
        if code != 200 or used != expected_counts[i]:
            all_chat_ok = False

    # Kiểm chứng quản trị lịch sử cuộc trò chuyện (rename, filter date/query, chronological messages, delete)
    rename_code, renamed = http_json(
        "PATCH",
        f"{base_url}/api/conversations/{conv_id}",
        {"title": "Benchmark 24 Messages (Capped 20 History)"},
        token=token,
    )
    today_str = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    qs = urllib.parse.urlencode({"q": "Capped 20 History", "from_date": today_str, "to_date": today_str, "page": 1, "page_size": 10})
    list_code, list_resp = http_json("GET", f"{base_url}/api/conversations?{qs}", token=token)
    found_in_list = any(item.get("id") == conv_id for item in (list_resp.get("items") or []))

    msgs_code, msgs_resp = http_json("GET", f"{base_url}/api/conversations/{conv_id}/messages", token=token)
    msgs = msgs_resp.get("messages") or []
    roles_alternating = (
        len(msgs) == 24
        and all(msgs[k]["role"] == ("user" if k % 2 == 0 else "assistant") for k in range(24))
    )

    del_code, _ = http_json("DELETE", f"{base_url}/api/conversations/{conv_id}", token=token)
    after_del_code, _ = http_json("GET", f"{base_url}/api/conversations/{conv_id}/messages", token=token)

    mgmt_ok = (
        rename_code == 200
        and renamed.get("title") == "Benchmark 24 Messages (Capped 20 History)"
        and list_code == 200
        and found_in_list
        and msgs_code == 200
        and roles_alternating
        and del_code == 200
        and after_del_code == 404
    )

    return {
        "id": "TC12_HISTORY_CAP_20",
        "passed": all_chat_ok and mgmt_ok,
        "expected_counts": expected_counts,
        "observed_counts": observed_counts,
        "total_persisted_messages": len(msgs),
        "chronological_roles_ok": roles_alternating,
        "conversation_mgmt_ok": mgmt_ok,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm thử bộ Prompt, Multi-turn & Ngưỡng 20 History RAG TLU")
    parser.add_argument("--api-url", default="http://localhost:8000", help="Base URL của rag-api")
    parser.add_argument(
        "--out",
        default="rag/prompt_test_report.md",
        help="Đường dẫn file Markdown lưu báo cáo kiểm thử",
    )
    parser.add_argument("--email", default="prompt_tester@thanglong.edu.vn", help="Email tài khoản test")
    parser.add_argument("--password", default="TestPrompt@2026!", help="Mật khẩu tài khoản test")
    args = parser.parse_args()

    base_url = args.api_url.rstrip("/")
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] Kiểm tra /health tại {base_url}/health ...")
    h_code, health = http_json("GET", f"{base_url}/health", timeout=30)
    if h_code != 200:
        print(f"[ERROR] /health trả mã {h_code}: {health}", file=sys.stderr)
        return 1

    print(
        f"      Qdrant points={health.get('points_count')} | "
        f"Chat history limit={health.get('chat_history_limit')} | "
        f"Vertex status={(health.get('vertex_ai') or {}).get('status')}"
    )

    print(f"[2/5] Xác thực tài khoản test ({args.email}) ...")
    token = ensure_test_token(base_url, args.email, args.password)

    _, conv_resp = http_json(
        "POST",
        f"{base_url}/api/conversations",
        {"title": f"Prompt Benchmark ({dt.datetime.now().strftime('%Y-%m-%d %H:%M')})"},
        token=token,
    )
    conv_id = conv_resp.get("id")

    print(f"[3/5] Chạy {len(TEST_CASES)} kịch bản kiểm thử dữ liệu RAG & chống bịa đặt ...")
    results_log: list[dict[str, Any]] = []
    passed_count = 0

    for idx, tc in enumerate(TEST_CASES, start=1):
        t0 = time.perf_counter()
        payload: dict[str, Any] = {
            "conversation_id": conv_id,
            "message": tc["query"],
            "include_history": False,
            **tc["filters"],
        }
        code, chat_resp = http_json("POST", f"{base_url}/api/chat", payload, token=token, timeout=180)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

        if code != 200:
            passed = False
            eval_note = f"HTTP {code}: {chat_resp}"
        else:
            passed, eval_note = evaluate_case(chat_resp, tc["expect_grounded"])

        if passed:
            passed_count += 1

        status_icon = "PASS" if passed else "FAIL"
        print(f"  [{idx:02d}/{len(TEST_CASES)}] {tc['id']} ({tc['category']}): {status_icon} ({elapsed_ms} ms) — {eval_note}")

        results_log.append(
            {
                "tc": tc,
                "http_code": code,
                "elapsed_ms": elapsed_ms,
                "passed": passed,
                "eval_note": eval_note,
                "response": chat_resp,
            }
        )

    print("[4/5] Chạy kịch bản TC11: Hội thoại nhiều lượt (Multi-turn Contextualized Follow-up) ...")
    mt_result = run_multiturn_followup_test(base_url, token)
    print(
        f"  -> TC11_MULTITURN: {'PASS' if mt_result['passed'] else 'FAIL'} "
        f"(turns={[t['history_messages_used'] for t in mt_result['turns']]}, "
        f"contextualized={[t['query_contextualized'] for t in mt_result['turns']]})"
    )

    print("[5/5] Chạy kịch bản TC12: Cửa sổ lịch sử 12 lượt (24 tin nhắn) kiểm chứng cắt đúng tối đa 20 tin nhắn & Quản trị hội thoại ...")
    hw_result = run_history_window_cap_20_test(base_url, token)
    print(
        f"  -> TC12_HISTORY_CAP_20: {'PASS' if hw_result['passed'] else 'FAIL'} "
        f"(observed={hw_result['observed_counts']}, mgmt_ok={hw_result['conversation_mgmt_ok']})"
    )

    total_suites = len(TEST_CASES) + 2
    total_passed = passed_count + (1 if mt_result["passed"] else 0) + (1 if hw_result["passed"] else 0)

    now_str = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M:%S UTC+7")
    v_status = health.get("vertex_ai") or {}

    md: list[str] = [
        "# Báo cáo Kiểm thử Dữ liệu RAG, Bộ Prompt, Multi-turn & Quản lý Lịch sử 20 Tin nhắn",
        "",
        f"- **Thời gian chạy:** `{now_str}`",
        f"- **API Endpoint:** `{base_url}`",
        f"- **Qdrant Collection:** `{health.get('collection')}` (`{health.get('points_count')}` chunks, `parents_available={health.get('parents_available')}`)",
        f"- **Embedding Model Local:** `{(health.get('model') or {}).get('model_name')}` (`backend={(health.get('model') or {}).get('backend')}`)",
        f"- **Giới hạn lịch sử gửi vào AI (`CHAT_HISTORY_LIMIT`):** `{health.get('chat_history_limit', 20)}` tin nhắn gần nhất (từ cũ → mới)",
        f"- **Trạng thái Vertex AI:** `{v_status.get('status')}` (model cấu hình: `{v_status.get('model')}`, mock fallback: `{v_status.get('mock_fallback_enabled')}`)",
        f"- **Kết quả tổng hợp:** **{total_passed}/{total_suites} kịch bản ĐẠT (PASS)**",
        "",
        "## 1. Bảng tổng hợp 10 kịch bản RAG & Chống bịa đặt",
        "",
        "| Mã | Nhóm chủ đề | Kỳ vọng căn cứ | Kết quả | Mode sinh câu trả lời | Số trích dẫn | Độ trễ E2E | Ghi chú đánh giá |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for entry in results_log:
        tc = entry["tc"]
        resp = entry["response"]
        mode = resp.get("mode", "error")
        cits = resp.get("citations") or []
        exp_str = "Có tài liệu TLU" if tc["expect_grounded"] else "Ngoài phạm vi (Từ chối)"
        res_badge = "PASS" if entry["passed"] else "FAIL"
        md.append(
            f"| `{tc['id']}` | {tc['category']} | {exp_str} | **{res_badge}** | `{mode}` | {len(cits)} | {entry['elapsed_ms']} ms | {entry['eval_note']} |"
        )

    md.extend(
        [
            "",
            "## 2. Kiểm thử Hội thoại Nhiều lượt & Ngưỡng cắt 20 Tin nhắn Lịch sử",
            "",
            f"### 2.1. `TC11_MULTITURN` — Câu hỏi nối tiếp phụ thuộc ngữ cảnh (**{'PASS' if mt_result['passed'] else 'FAIL'}**)",
            "",
            "| Lượt | Câu hỏi của sinh viên | `history_messages_used` | Ghép ngữ cảnh Qdrant | Truy vấn Qdrant thực tế (`effective_query`) | Tài liệu Top-1 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for t in mt_result["turns"]:
        md.append(
            f"| {t['turn']} | {t['message']} | `{t['history_messages_used']}` (kỳ vọng `{t['expected_history_used']}`) | "
            f"`{t['query_contextualized']}` | `{t['effective_query']}` | {t['top_title']} |"
        )

    md.extend(
        [
            "",
            f"### 2.2. `TC12_HISTORY_CAP_20` — Trượt cửa sổ 12 lượt / 24 tin nhắn & Quản trị hội thoại (**{'PASS' if hw_result['passed'] else 'FAIL'}**)",
            "",
            f"- **Chuỗi `history_messages_used` kỳ vọng qua 12 lượt:** `{hw_result['expected_counts']}`",
            f"- **Chuỗi `history_messages_used` thực tế đo được:** `{hw_result['observed_counts']}`",
            f"- **Tổng số tin nhắn lưu bền vững trong DB:** `{hw_result['total_persisted_messages']}` tin nhắn (luân phiên `user` → `assistant`: `{hw_result['chronological_roles_ok']}`)",
            f"- **Quản trị hội thoại (`PATCH` đổi tên, `GET` tìm kiếm `q` + lọc `from_date`/`to_date`, `DELETE` xóa sạch):** `{hw_result['conversation_mgmt_ok']}`",
            "",
            "## 3. Chi tiết từng kịch bản truy vấn học vụ (`TC01` – `TC10`)",
            "",
        ]
    )

    for entry in results_log:
        tc = entry["tc"]
        resp = entry["response"]
        cits = resp.get("citations") or []
        retrieval = resp.get("retrieval") or {}
        grounding = retrieval.get("grounding") or {}
        answer = str(resp.get("answer") or "(Không có nội dung)")

        md.extend(
            [
                f"### {tc['id']} — {tc['category']} ({'PASS' if entry['passed'] else 'FAIL'})",
                "",
                f"- **Câu hỏi:** {tc['query']}",
                f"- **Bộ lọc:** `{json.dumps(tc['filters'], ensure_ascii=False)}`",
                f"- **Retrieval:** `mode={retrieval.get('search_mode')}`, `took_ms={retrieval.get('took_ms')}`, "
                f"`grounding={grounding.get('is_grounded')}` (`overlap={grounding.get('keyword_overlap_ratio')}`, "
                f"`matched={grounding.get('matched_keywords')}`, `missing_anchors={grounding.get('missing_anchors')}`)",
                f"- **Generation Mode:** `{resp.get('mode')}` (`model_used={resp.get('model_used')}`)",
                "",
                "**Trích dẫn truy xuất được:**",
            ]
        )
        if not cits:
            md.append("- *(Không gắn trích dẫn do câu hỏi ngoài phạm vi / thiếu căn cứ)*")
        else:
            for c in cits:
                md.append(
                    f"- `[{c.get('index')}]` **{c.get('title')}** "
                    f"(`doc_id={c.get('doc_id')}`, `year={c.get('year')}`, `score={c.get('score')}`) "
                    f"— Nguồn: {c.get('source_page_url') or c.get('target_url') or c.get('docx_path')}"
                )

        md.extend(
            [
                "",
                "**Câu trả lời của hệ thống:**",
                "",
                "```markdown",
                answer,
                "```",
                "",
            ]
        )

    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"\n[DONE] Đã lưu báo cáo kiểm thử tại: {out_path} ({total_passed}/{total_suites} PASS)")
    return 0 if total_passed == total_suites else 2


if __name__ == "__main__":
    raise SystemExit(main())
