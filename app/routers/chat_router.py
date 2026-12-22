"""
Quản lý cuộc trò chuyện & Chat RAG cho người dùng đã đăng nhập:
- GET    /api/conversations
- POST   /api/conversations
- GET    /api/conversations/{conversation_id}
- GET    /api/conversations/{conversation_id}/messages
- PATCH  /api/conversations/{conversation_id}
- DELETE /api/conversations/{conversation_id}
- POST   /api/chat
- POST   /api/conversations/{conversation_id}/chat
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.agentic_rag import AgenticResult, run_agentic_chat, stream_agentic_chat
from app.auth import get_current_user
from app.database import get_db
from app.models import Conversation, Message, User, utc_now
from app.rag_engine import execute_rag_search
from app.vertex_client import vertex_client

router = APIRouter(prefix="/api", tags=["Conversations & Chat"])

def get_chat_history_limit() -> int:
    try:
        val = int(os.getenv("CHAT_HISTORY_LIMIT", "20"))
        return max(1, min(100, val))
    except ValueError:
        return 20


def parse_iso_date_filter(raw: str | None, end_of_day: bool = False) -> datetime | None:
    if not raw or not raw.strip():
        return None
    s = raw.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            dt_obj = datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            if end_of_day:
                dt_obj = dt_obj + timedelta(days=1) - timedelta(microseconds=1)
            return dt_obj
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt_obj = datetime.fromisoformat(s)
        if dt_obj.tzinfo is None:
            dt_obj = dt_obj.replace(tzinfo=timezone.utc)
        return dt_obj
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Định dạng thời gian không hợp lệ (`{raw}`). Dùng YYYY-MM-DD hoặc ISO-8601.",
        ) from exc


class CreateConversationRequest(BaseModel):
    title: str | None = Field(default=None, max_length=500, description="Tiêu đề cuộc trò chuyện")


class UpdateConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=500, description="Tiêu đề mới")


class ChatRequest(BaseModel):
    conversation_id: str | None = Field(
        default=None,
        description="ID cuộc trò chuyện hiện có (nếu để trống sẽ tự động tạo cuộc trò chuyện mới)",
    )
    message: str = Field(..., min_length=1, max_length=4000, description="Nội dung câu hỏi học vụ")
    top_k: int = Field(default=5, ge=1, le=20, description="Số đoạn tài liệu truy xuất từ Qdrant")
    topic_slug: str | None = Field(default=None, description="Lọc theo chủ đề (hoc-bong, hoc-phi, tot-nghiep...)")
    year: int | None = Field(default=None, description="Lọc chính xác theo năm văn bản")
    min_year: int | None = Field(default=None, description="Lọc văn bản từ năm này trở đi")
    academic_year: str | None = Field(default=None, description="Lọc theo năm học (vd: 2025-2026)")
    cohort: str | None = Field(default=None, description="Lọc theo khóa/hệ (vd: K36, K38)")
    dense_only: bool = Field(default=False, description="Chỉ tìm bằng Dense vector")
    include_history: bool = Field(
        default=True,
        description="Đính kèm tối đa CHAT_HISTORY_LIMIT (mặc định 20) tin nhắn gần nhất vào AI",
    )
    history_limit: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Ghi đè số tin nhắn lịch sử tối đa (mặc định đọc CHAT_HISTORY_LIMIT=20 từ .env)",
    )


def _auto_title_from_message(message: str, max_len: int = 72) -> str:
    cleaned = re.sub(r"\s+", " ", message).strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def _preview_text(text: str, max_len: int = 120) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def _get_authorized_conversation(
    db: Session,
    conversation_id: str,
    current_user: User,
) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy cuộc trò chuyện.",
        )
    if conv.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền truy cập cuộc trò chuyện này.",
        )
    return conv


def fetch_conversation_stats(
    db: Session,
    conv_ids: list[str],
) -> tuple[dict[str, int], dict[str, str]]:
    if not conv_ids:
        return {}, {}

    cnt_rows = db.execute(
        select(Message.conversation_id, func.count(Message.id))
        .where(Message.conversation_id.in_(conv_ids))
        .group_by(Message.conversation_id)
    ).all()
    msg_counts = {str(cid): int(cnt) for cid, cnt in cnt_rows}

    # Lấy tin nhắn mới nhất của từng cuộc trò chuyện để hiển thị preview
    latest_subq = (
        select(
            Message.conversation_id.label("cid"),
            func.max(Message.created_at).label("max_created"),
        )
        .where(Message.conversation_id.in_(conv_ids))
        .group_by(Message.conversation_id)
        .subquery()
    )
    latest_msgs = db.execute(
        select(Message.conversation_id, Message.content).join(
            latest_subq,
            (Message.conversation_id == latest_subq.c.cid)
            & (Message.created_at == latest_subq.c.max_created),
        )
    ).all()
    previews: dict[str, str] = {}
    for cid, content in latest_msgs:
        previews[str(cid)] = _preview_text(str(content or ""))

    return msg_counts, previews


@router.get("/conversations")
def list_conversations(
    q: str | None = Query(default=None, description="Tìm theo tiêu đề hoặc nội dung tin nhắn"),
    from_date: str | None = Query(default=None, description="Lọc từ ngày/thời gian (YYYY-MM-DD hoặc ISO-8601)"),
    to_date: str | None = Query(default=None, description="Lọc đến ngày/thời gian (YYYY-MM-DD hoặc ISO-8601)"),
    page: int | None = Query(default=None, ge=1, description="Số trang (tùy chọn, ưu tiên hơn offset nếu truyền)"),
    page_size: int | None = Query(default=None, ge=1, le=200, description="Kích thước trang"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if page is not None:
        eff_limit = page_size or limit
        eff_offset = (page - 1) * eff_limit
        eff_page = page
    else:
        eff_limit = page_size or limit
        eff_offset = offset
        eff_page = (eff_offset // eff_limit) + 1

    base_stmt = select(Conversation).where(Conversation.user_id == current_user.id)
    count_stmt = select(func.count(Conversation.id)).where(Conversation.user_id == current_user.id)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        msg_match_subq = (
            select(Message.conversation_id)
            .where(Message.content.ilike(pattern))
            .subquery()
        )
        cond = or_(
            Conversation.title.ilike(pattern),
            Conversation.id.in_(select(msg_match_subq.c.conversation_id)),
        )
        base_stmt = base_stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    dt_from = parse_iso_date_filter(from_date, end_of_day=False)
    if dt_from is not None:
        base_stmt = base_stmt.where(Conversation.updated_at >= dt_from)
        count_stmt = count_stmt.where(Conversation.updated_at >= dt_from)

    dt_to = parse_iso_date_filter(to_date, end_of_day=True)
    if dt_to is not None:
        base_stmt = base_stmt.where(Conversation.updated_at <= dt_to)
        count_stmt = count_stmt.where(Conversation.updated_at <= dt_to)

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        base_stmt.order_by(Conversation.updated_at.desc()).offset(eff_offset).limit(eff_limit)
    ).all()

    msg_counts, previews = fetch_conversation_stats(db, [c.id for c in rows])

    return {
        "items": [
            c.to_dict(
                message_count=msg_counts.get(c.id, 0),
                last_message_preview=previews.get(c.id),
            )
            for c in rows
        ],
        "total": total,
        "limit": eff_limit,
        "offset": eff_offset,
        "page": eff_page,
        "page_size": eff_limit,
        "total_pages": max(1, math.ceil(total / eff_limit)) if total else 0,
    }


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    req: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    title = (req.title or "").strip() or "Cuộc trò chuyện mới"
    conv = Conversation(user_id=current_user.id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv.to_dict(message_count=0)


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = _get_authorized_conversation(db, conversation_id, current_user)
    msg_counts, previews = fetch_conversation_stats(db, [conv.id])
    return conv.to_dict(
        message_count=msg_counts.get(conv.id, 0),
        last_message_preview=previews.get(conv.id),
    )


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = _get_authorized_conversation(db, conversation_id, current_user)
    msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc(), Message.role.desc())
    ).all()
    return {
        "conversation": conv.to_dict(message_count=len(msgs)),
        "messages": [m.to_dict() for m in msgs],
    }


@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: str,
    req: UpdateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = _get_authorized_conversation(db, conversation_id, current_user)
    new_title = req.title.strip()
    if not new_title:
        raise HTTPException(status_code=422, detail="Tiêu đề không được để trống.")
    conv.title = new_title
    conv.updated_at = utc_now()
    db.commit()
    db.refresh(conv)
    msg_cnt = int(
        db.scalar(select(func.count(Message.id)).where(Message.conversation_id == conv.id)) or 0
    )
    return conv.to_dict(message_count=msg_cnt)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = _get_authorized_conversation(db, conversation_id, current_user)
    db.delete(conv)
    db.commit()
    return {"status": "deleted", "id": conversation_id}


def _prepare_chat_context(
    req: ChatRequest, current_user: User, db: Session, forced_conversation_id: str | None,
) -> dict[str, Any]:
    user_text = req.message.strip()
    if not user_text:
        raise HTTPException(status_code=422, detail="Nội dung câu hỏi không được để trống.")
    conv_id = (forced_conversation_id or req.conversation_id or "").strip() or None
    created_new_conv = False
    if conv_id:
        conv = _get_authorized_conversation(db, conv_id, current_user)
    else:
        conv = Conversation(user_id=current_user.id, title=_auto_title_from_message(user_text))
        created_new_conv = True
    if not req.include_history:
        effective_history_limit = 0
    elif req.history_limit is not None:
        effective_history_limit = req.history_limit
    else:
        effective_history_limit = get_chat_history_limit()
    history_turns: list[dict[str, Any]] = []
    existing_msg_count = 0
    if not created_new_conv:
        existing_msg_count = int(
            db.scalar(select(func.count(Message.id)).where(Message.conversation_id == conv.id)) or 0
        )
        if effective_history_limit > 0 and existing_msg_count > 0:
            recent_msgs = db.scalars(
                select(Message).where(Message.conversation_id == conv.id)
                .order_by(Message.created_at.desc(), Message.role.asc()).limit(effective_history_limit)
            ).all()
            for message in reversed(recent_msgs):
                history_turns.append({
                    "id": message.id, "role": message.role, "content": message.content,
                    "created_at": message.created_at.isoformat() if message.created_at else None,
                })
    if not created_new_conv and existing_msg_count == 0 and conv.title == "Cuộc trò chuyện mới":
        conv.title = _auto_title_from_message(user_text)
    filters_dict: dict[str, Any] = {
        "top_k": req.top_k, "topic_slug": req.topic_slug, "year": req.year,
        "min_year": req.min_year, "academic_year": req.academic_year,
        "cohort": req.cohort, "dense_only": req.dense_only,
    }
    clean_filters = {key: value for key, value in filters_dict.items() if value is not None and value is not False}
    return {
        "user_text": user_text, "conv": conv, "created_new_conv": created_new_conv,
        "existing_msg_count": existing_msg_count, "history_turns": history_turns,
        "history_messages_used": len(history_turns), "effective_history_limit": effective_history_limit,
        "filters_dict": filters_dict, "clean_filters": clean_filters,
    }


def _persist_chat_result(
    db: Session, conv: Conversation, created_new_conv: bool, existing_msg_count: int,
    user_text: str, clean_filters: dict[str, Any], history_messages_used: int,
    effective_history_limit: int, req: ChatRequest, result: AgenticResult,
) -> dict[str, Any]:
    retrieval = result.retrieval
    final_citations = result.used_citations
    if created_new_conv:
        db.add(conv)
        db.flush()
    filters_json_str = json.dumps(clean_filters, ensure_ascii=False)
    citations_json_str = json.dumps(final_citations, ensure_ascii=False)
    t_user = utc_now()
    t_assistant = t_user + timedelta(milliseconds=1)
    user_msg = Message(
        conversation_id=conv.id, role="user", content=user_text, citations_json=None,
        filters_json=filters_json_str, model_used=None, prompt_tokens=None, completion_tokens=None,
        created_at=t_user,
    )
    db.add(user_msg)
    db.flush()
    assistant_msg = Message(
        conversation_id=conv.id, role="assistant", content=result.answer,
        citations_json=citations_json_str, filters_json=filters_json_str,
        model_used=result.model_used, prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens, created_at=t_assistant,
    )
    db.add(assistant_msg)
    conv.updated_at = t_assistant
    db.commit()
    db.refresh(conv)
    db.refresh(user_msg)
    db.refresh(assistant_msg)
    assistant_dict = assistant_msg.to_dict()
    assistant_dict["mode"] = result.mode
    assistant_dict["history_messages_used"] = history_messages_used
    return {
        "conversation_id": conv.id,
        "conversation": conv.to_dict(message_count=existing_msg_count + 2,
                                      last_message_preview=_preview_text(result.answer)),
        "answer": result.answer, "mode": result.mode, "model_used": result.model_used,
        "history_messages_used": history_messages_used, "history_limit": effective_history_limit,
        "citations": final_citations, "user_message": user_msg.to_dict(),
        "assistant_message": assistant_dict,
        "generation": {
            "mode": result.mode, "model_used": result.model_used,
            "prompt_tokens": result.prompt_tokens, "completion_tokens": result.completion_tokens,
            "vertex_configured": vertex_client.is_configured(), "fallback_reason": result.fallback_reason,
            "history_messages_used": history_messages_used, "history_limit": effective_history_limit,
            "ttft_ms": result.ttft_ms, "total_ms": result.total_ms,
        },
        "retrieval": {
            "collection": retrieval["collection"], "search_mode": retrieval["search_mode"],
            "top_k": req.top_k, "total_hits": retrieval["total"], "took_ms": retrieval["took_ms"],
            "history_messages_used": history_messages_used, "effective_query": retrieval["effective_query"],
            "query_contextualized": retrieval["query_contextualized"], "grounding": retrieval["grounding"],
            "filters": clean_filters, "agent": retrieval["agent"],
        },
    }


def _handle_rag_chat(
    req: ChatRequest, current_user: User, db: Session, forced_conversation_id: str | None = None,
) -> dict[str, Any]:
    context = _prepare_chat_context(req, current_user, db, forced_conversation_id)
    result = run_agentic_chat(
        question=context["user_text"], history_turns=context["history_turns"],
        filters=context["filters_dict"], client=vertex_client, search_fn=execute_rag_search,
    )
    return _persist_chat_result(
        db, context["conv"], context["created_new_conv"], context["existing_msg_count"],
        context["user_text"], context["clean_filters"], context["history_messages_used"],
        context["effective_history_limit"], req, result,
    )


def _sse_chat(
    req: ChatRequest, current_user: User, db: Session, forced_conversation_id: str | None = None,
) -> StreamingResponse:
    context = _prepare_chat_context(req, current_user, db, forced_conversation_id)
    def events() -> Iterator[str]:
        try:
            for ev in stream_agentic_chat(
                question=context["user_text"], history_turns=context["history_turns"],
                filters=context["filters_dict"], client=vertex_client, search_fn=execute_rag_search,
            ):
                event = ev.get("event")
                if event in {"status", "delta"}:
                    yield f"event: {event}\ndata: {json.dumps(ev['data'], ensure_ascii=False)}\n\n"
                elif event == "result":
                    payload = _persist_chat_result(
                        db, context["conv"], context["created_new_conv"], context["existing_msg_count"],
                        context["user_text"], context["clean_filters"], context["history_messages_used"],
                        context["effective_history_limit"], req, ev["data"],
                    )
                    yield f"event: done\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'detail': str(exc)}, ensure_ascii=False)}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no",
    })


@router.post("/chat")
def chat_rag(req: ChatRequest, current_user: User = Depends(get_current_user),
             db: Session = Depends(get_db)) -> dict[str, Any]:
    return _handle_rag_chat(req=req, current_user=current_user, db=db)


@router.post("/conversations/{conversation_id}/chat")
def chat_in_conversation(conversation_id: str, req: ChatRequest,
                         current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return _handle_rag_chat(req=req, current_user=current_user, db=db, forced_conversation_id=conversation_id)


@router.post("/chat/stream")
def chat_rag_stream(req: ChatRequest, current_user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> StreamingResponse:
    return _sse_chat(req, current_user, db)


@router.post("/conversations/{conversation_id}/chat/stream")
def chat_in_conversation_stream(conversation_id: str, req: ChatRequest,
                                current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> StreamingResponse:
    return _sse_chat(req, current_user, db, forced_conversation_id=conversation_id)
