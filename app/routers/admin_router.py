"""
Admin Endpoints (`/api/admin/*`, bắt buộc role == "admin"):
- GET    /api/admin/overview
- GET    /api/admin/users
- PATCH  /api/admin/users/{user_id}
- DELETE /api/admin/users/{user_id}
- GET    /api/admin/conversations
- GET    /api/admin/conversations/{conversation_id}/messages
- PATCH  /api/admin/conversations/{conversation_id}
- DELETE /api/admin/conversations/{conversation_id}
"""

from __future__ import annotations

import math
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.auth import require_admin
from app.database import get_db
from app.models import Conversation, Message, User, utc_now
from app.rag_engine import get_qdrant_summary
from app.routers.chat_router import (
    UpdateConversationRequest,
    fetch_conversation_stats,
    get_chat_history_limit,
    parse_iso_date_filter,
)
from app.vertex_client import vertex_client

router = APIRouter(prefix="/api/admin", tags=["Admin"])


class AdminUpdateUserRequest(BaseModel):
    role: str | None = Field(default=None, description="Vai trò: student | admin")
    is_active: bool | None = Field(default=None, description="Trạng thái kích hoạt tài khoản")
    full_name: str | None = Field(default=None, max_length=255, description="Họ và tên")
    student_code: str | None = Field(default=None, max_length=64, description="Mã sinh viên")


@router.get("/overview")
def admin_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    active_users = int(
        db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    )
    admin_users = int(
        db.scalar(select(func.count(User.id)).where(User.role == "admin")) or 0
    )
    total_conversations = int(db.scalar(select(func.count(Conversation.id))) or 0)
    total_messages = int(db.scalar(select(func.count(Message.id))) or 0)

    qdrant_info = get_qdrant_summary()
    v_info = vertex_client.get_status()

    return {
        "users": total_users,
        "active_users": active_users,
        "inactive_users": max(0, total_users - active_users),
        "admin_users": admin_users,
        "student_users": max(0, total_users - admin_users),
        "conversations": total_conversations,
        "messages": total_messages,
        "chat_history_limit": get_chat_history_limit(),
        "qdrant_points": qdrant_info["points_count"],
        "vertex_ai": v_info["status"],  # "configured" | "mock_mode"
        "qdrant_details": qdrant_info,
        "vertex_ai_details": v_info,
    }


@router.get("/users")
def admin_list_users(
    q: str | None = Query(default=None, description="Tìm kiếm theo email, họ tên hoặc mã SV"),
    role: str | None = Query(default=None, description="Lọc theo vai trò: student | admin"),
    is_active: bool | None = Query(default=None, description="Lọc theo trạng thái hoạt động"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(User)
    count_stmt = select(func.count(User.id))

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        cond = or_(
            User.email.ilike(pattern),
            User.full_name.ilike(pattern),
            User.student_code.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if role and role.strip():
        stmt = stmt.where(User.role == role.strip())
        count_stmt = count_stmt.where(User.role == role.strip())

    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
        count_stmt = count_stmt.where(User.is_active.is_(is_active))

    total = int(db.scalar(count_stmt) or 0)
    offset = (page - 1) * page_size
    users = db.scalars(
        stmt.order_by(User.created_at.desc()).offset(offset).limit(page_size)
    ).all()

    user_ids = [u.id for u in users]
    conv_counts: dict[str, int] = {}
    if user_ids:
        rows = db.execute(
            select(Conversation.user_id, func.count(Conversation.id))
            .where(Conversation.user_id.in_(user_ids))
            .group_by(Conversation.user_id)
        ).all()
        conv_counts = {str(uid): int(cnt) for uid, cnt in rows}

    return {
        "items": [u.to_dict(conversation_count=conv_counts.get(u.id, 0)) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total else 0,
    }


@router.patch("/users/{user_id}")
def admin_update_user(
    user_id: str,
    req: AdminUpdateUserRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")

    if req.role is not None:
        new_role = req.role.strip().lower()
        if new_role not in ("student", "admin"):
            raise HTTPException(status_code=422, detail="Vai trò chỉ nhận 'student' hoặc 'admin'.")
        if target.id == current_admin.id and new_role != "admin":
            raise HTTPException(status_code=400, detail="Không thể tự hạ quyền quản trị của chính mình.")
        target.role = new_role

    if req.is_active is not None:
        if target.id == current_admin.id and not req.is_active:
            raise HTTPException(status_code=400, detail="Không thể tự khóa tài khoản của chính mình.")
        target.is_active = req.is_active

    if req.full_name is not None:
        cleaned_name = req.full_name.strip()
        if not cleaned_name:
            raise HTTPException(status_code=422, detail="Họ và tên không được để trống.")
        target.full_name = cleaned_name

    if req.student_code is not None:
        target.student_code = req.student_code.strip() or None

    target.updated_at = utc_now()
    db.commit()
    db.refresh(target)

    conv_cnt = int(
        db.scalar(select(func.count(Conversation.id)).where(Conversation.user_id == target.id)) or 0
    )
    return target.to_dict(conversation_count=conv_cnt)


@router.delete("/users/{user_id}")
def admin_delete_user(
    user_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể tự xóa tài khoản quản trị của chính mình.",
        )

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")

    db.delete(target)
    db.commit()
    return {"status": "deleted", "id": user_id}


@router.get("/conversations")
def admin_list_conversations(
    user_id: str | None = Query(default=None, description="Lọc theo ID người dùng"),
    q: str | None = Query(default=None, description="Tìm kiếm theo tiêu đề hội thoại, nội dung tin nhắn hoặc email/tên/mã SV"),
    from_date: str | None = Query(default=None, description="Lọc từ ngày/thời gian (YYYY-MM-DD hoặc ISO-8601)"),
    to_date: str | None = Query(default=None, description="Lọc đến ngày/thời gian (YYYY-MM-DD hoặc ISO-8601)"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(Conversation).join(User, Conversation.user_id == User.id).options(joinedload(Conversation.user))
    count_stmt = select(func.count(Conversation.id)).join(User, Conversation.user_id == User.id)

    if user_id and user_id.strip():
        stmt = stmt.where(Conversation.user_id == user_id.strip())
        count_stmt = count_stmt.where(Conversation.user_id == user_id.strip())

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        msg_match_subq = (
            select(Message.conversation_id)
            .where(Message.content.ilike(pattern))
            .subquery()
        )
        cond = or_(
            Conversation.title.ilike(pattern),
            User.email.ilike(pattern),
            User.full_name.ilike(pattern),
            User.student_code.ilike(pattern),
            Conversation.id.in_(select(msg_match_subq.c.conversation_id)),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    dt_from = parse_iso_date_filter(from_date, end_of_day=False)
    if dt_from is not None:
        stmt = stmt.where(Conversation.updated_at >= dt_from)
        count_stmt = count_stmt.where(Conversation.updated_at >= dt_from)

    dt_to = parse_iso_date_filter(to_date, end_of_day=True)
    if dt_to is not None:
        stmt = stmt.where(Conversation.updated_at <= dt_to)
        count_stmt = count_stmt.where(Conversation.updated_at <= dt_to)

    total = int(db.scalar(count_stmt) or 0)
    offset = (page - 1) * page_size
    convs = db.scalars(
        stmt.order_by(Conversation.updated_at.desc()).offset(offset).limit(page_size)
    ).all()

    msg_counts, previews = fetch_conversation_stats(db, [c.id for c in convs])

    return {
        "items": [
            c.to_dict(
                message_count=msg_counts.get(c.id, 0),
                include_user=True,
                last_message_preview=previews.get(c.id),
            )
            for c in convs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total else 0,
    }


@router.get("/conversations/{conversation_id}/messages")
def admin_get_conversation_messages(
    conversation_id: str,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = db.scalar(
        select(Conversation)
        .options(joinedload(Conversation.user))
        .where(Conversation.id == conversation_id)
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy cuộc trò chuyện.")

    msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc(), Message.role.desc())
    ).all()
    return {
        "conversation": conv.to_dict(message_count=len(msgs), include_user=True),
        "messages": [m.to_dict() for m in msgs],
    }


@router.patch("/conversations/{conversation_id}")
def admin_rename_conversation(
    conversation_id: str,
    req: UpdateConversationRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = db.scalar(
        select(Conversation)
        .options(joinedload(Conversation.user))
        .where(Conversation.id == conversation_id)
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy cuộc trò chuyện.")

    new_title = req.title.strip()
    if not new_title:
        raise HTTPException(status_code=422, detail="Tiêu đề không được để trống.")
    conv.title = new_title
    conv.updated_at = utc_now()
    db.commit()
    db.refresh(conv)
    msg_counts, previews = fetch_conversation_stats(db, [conv.id])
    return conv.to_dict(
        message_count=msg_counts.get(conv.id, 0),
        include_user=True,
        last_message_preview=previews.get(conv.id),
    )


@router.delete("/conversations/{conversation_id}")
def admin_delete_conversation(
    conversation_id: str,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy cuộc trò chuyện.")

    db.delete(conv)
    db.commit()
    return {"status": "deleted", "id": conversation_id}
