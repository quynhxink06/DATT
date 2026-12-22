"""
SQLAlchemy ORM Models cho hệ thống RAG Học vụ Đại học Thăng Long:
- users
- conversations
- messages
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.mysql import DATETIME as MYSQL_DATETIME
from sqlalchemy.dialects.mysql import LONGTEXT as MYSQL_LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


UTCDateTime = DateTime(timezone=True).with_variant(MYSQL_DATETIME(fsp=6), "mysql")
MessageText = Text().with_variant(MYSQL_LONGTEXT(), "mysql")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    student_code: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="student")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    conversations: Mapped[list[Conversation]] = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self, conversation_count: int | None = None) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "student_code": self.student_code,
            "role": self.role,
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if conversation_count is not None:
            data["conversation_count"] = conversation_count
        return data


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, index=True, nullable=False, default=utc_now, onupdate=utc_now
    )

    user: Mapped[User] = relationship("User", back_populates="conversations")
    messages: Mapped[list[Message]] = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Message.created_at.asc()",
    )

    def to_dict(
        self,
        message_count: int | None = None,
        include_user: bool = False,
        last_message_preview: str | None = None,
    ) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if message_count is not None:
            data["message_count"] = message_count
        if last_message_preview is not None:
            data["last_message_preview"] = last_message_preview
        if include_user and self.user is not None:
            data["user_email"] = self.user.email
            data["user_full_name"] = self.user.full_name
            data["user_student_code"] = self.user.student_code
            data["user"] = {
                "id": self.user.id,
                "email": self.user.email,
                "full_name": self.user.full_name,
                "student_code": self.user.student_code,
            }
        return data


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(MessageText, nullable=False)
    citations_json: Mapped[str | None] = mapped_column(MessageText, nullable=True)
    filters_json: Mapped[str | None] = mapped_column(MessageText, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, index=True, nullable=False, default=utc_now
    )

    conversation: Mapped[Conversation] = relationship("Conversation", back_populates="messages")

    def to_dict(self) -> dict[str, Any]:
        citations: list[dict[str, Any]] = []
        if self.citations_json:
            try:
                parsed = json.loads(self.citations_json)
                if isinstance(parsed, list):
                    citations = parsed
            except json.JSONDecodeError:
                citations = []

        filters: dict[str, Any] | None = None
        if self.filters_json:
            try:
                parsed_f = json.loads(self.filters_json)
                if isinstance(parsed_f, dict):
                    filters = parsed_f
            except json.JSONDecodeError:
                filters = None

        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "content": self.content,
            "citations": citations,
            "filters": filters,
            "model_used": self.model_used,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
