"""
Auth Endpoints:
- POST /api/auth/register
- POST /api/auth/login
- GET  /api/auth/me
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    normalize_email,
    verify_password,
)
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="Email đăng ký")
    password: str = Field(..., min_length=6, max_length=128, description="Mật khẩu (tối thiểu 6 ký tự)")
    full_name: str = Field(..., min_length=1, max_length=255, description="Họ và tên sinh viên")
    student_code: str | None = Field(default=None, max_length=64, description="Mã sinh viên (vd: A45123)")


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="Email đăng nhập")
    password: str = Field(..., min_length=1, max_length=128, description="Mật khẩu")


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(req: RegisterRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    email = normalize_email(req.email)
    full_name = req.full_name.strip()
    if not full_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Họ và tên không được để trống.",
        )

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email này đã được đăng ký.",
        )

    student_code = req.student_code.strip() if req.student_code and req.student_code.strip() else None

    user = User(
        email=email,
        full_name=full_name,
        student_code=student_code,
        password_hash=hash_password(req.password),
        role="student",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token, expires_in = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": user.to_dict(),
    }


@router.post("/login")
def login_user(req: LoginRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    email = normalize_email(req.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị khóa hoặc vô hiệu hóa. Vui lòng liên hệ quản trị viên.",
        )

    token, expires_in = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": user.to_dict(),
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    return current_user.to_dict()
