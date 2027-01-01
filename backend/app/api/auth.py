from __future__ import annotations

import re
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from app.api.deps import require_authenticated_user
from app.db.database import get_db
from app.schemas.books import ImageDataUrlRequest
from app.services.auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    create_session,
    delete_other_sessions,
    delete_session,
    get_session_user,
    has_account,
    hash_password,
    verify_password,
)
from app.services.images import ImageTooLargeError, decode_image_data_url

router = APIRouter(prefix="/auth", tags=["auth"])

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")
_MAX_AVATAR_BYTES = 1 * 1024 * 1024  # 1 MB


class SetupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=40)
    display_name: str = Field(default="", max_length=80)
    password: str = Field(..., min_length=8, max_length=200)

    @field_validator("username")
    @classmethod
    def valid_username(cls, value: str) -> str:
        clean = value.strip()
        if not _USERNAME_RE.match(clean):
            raise ValueError(
                "Tên đăng nhập gồm 3–40 ký tự chữ, số, dấu chấm, gạch dưới hoặc gạch nối."
            )
        return clean


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=40)
    password: str = Field(..., min_length=1, max_length=200)


class UpdateProfileRequest(BaseModel):
    display_name: str = Field(..., max_length=80)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=200)
    new_password: str = Field(..., min_length=8, max_length=200)


def _user_payload(user: sqlite3.Row) -> dict:
    has_avatar = bool(user["has_avatar"])
    return {
        "username": user["username"],
        "display_name": user["display_name"] or user["username"],
        "has_avatar": has_avatar,
        "avatar_url": "/auth/avatar" if has_avatar else None,
    }


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
    )


@router.get("/status")
def auth_status(
    request: Request,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    account_exists = has_account(db)
    user = (
        get_session_user(db, request.cookies.get(SESSION_COOKIE_NAME))
        if account_exists
        else None
    )
    return {
        "has_account": account_exists,
        "authenticated": user is not None,
        "user": _user_payload(user) if user is not None else None,
    }


@router.post("/setup", status_code=status.HTTP_201_CREATED)
def setup_account(
    payload: SetupRequest,
    response: Response,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    db.execute("BEGIN IMMEDIATE")
    try:
        if has_account(db):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Tài khoản cục bộ đã tồn tại.",
            )
        display_name = payload.display_name.strip() or payload.username
        pw_hash = hash_password(payload.password)
        cursor = db.execute(
            """
            INSERT INTO users (username, password_hash, display_name)
            VALUES (?, ?, ?)
            """,
            (payload.username, pw_hash, display_name),
        )
        user_id = int(cursor.lastrowid)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except sqlite3.IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tài khoản cục bộ đã tồn tại.",
        ) from error
    except Exception:
        db.rollback()
        raise

    raw_token = create_session(db, user_id)
    _set_session_cookie(response, raw_token)
    user = get_session_user(db, raw_token)
    return {
        "has_account": True,
        "authenticated": True,
        "user": _user_payload(user),
    }


@router.post("/login")
def login(
    payload: LoginRequest,
    response: Response,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    row = db.execute(
        "SELECT id, password_hash FROM users WHERE username = ?",
        (payload.username.strip(),),
    ).fetchone()
    if row is None or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sai tên đăng nhập hoặc mật khẩu",
        )
    raw_token = create_session(db, int(row["id"]))
    _set_session_cookie(response, raw_token)
    user = get_session_user(db, raw_token)
    return {
        "has_account": True,
        "authenticated": True,
        "user": _user_payload(user),
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    delete_session(db, request.cookies.get(SESSION_COOKIE_NAME))
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")
    return {"ok": True}


@router.patch("/me")
def update_me(
    payload: UpdateProfileRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    user: Annotated[sqlite3.Row, Depends(require_authenticated_user)],
):
    display_name = payload.display_name.strip() or user["username"]
    db.execute(
        "UPDATE users SET display_name = ? WHERE id = ?",
        (display_name, user["id"]),
    )
    db.commit()
    updated = db.execute(
        """
        SELECT id, username, display_name, avatar_mime,
               CASE WHEN avatar IS NOT NULL THEN 1 ELSE 0 END AS has_avatar,
               created_at
        FROM users WHERE id = ?
        """,
        (user["id"],),
    ).fetchone()
    return _user_payload(updated)


@router.post("/password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    user: Annotated[sqlite3.Row, Depends(require_authenticated_user)],
):
    row = db.execute(
        "SELECT password_hash FROM users WHERE id = ?",
        (user["id"],),
    ).fetchone()
    if row is None or not verify_password(payload.current_password, row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Mật khẩu hiện tại không đúng.",
        )
    new_hash = hash_password(payload.new_password)
    db.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (new_hash, user["id"]),
    )
    db.commit()
    delete_other_sessions(
        db,
        int(user["id"]),
        keep_raw_token=request.cookies.get(SESSION_COOKIE_NAME),
    )
    return {"ok": True}


@router.put("/avatar")
def upload_avatar(
    payload: ImageDataUrlRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    user: Annotated[sqlite3.Row, Depends(require_authenticated_user)],
):
    try:
        mime, data = decode_image_data_url(
            payload.data_url, max_bytes=_MAX_AVATAR_BYTES
        )
    except ImageTooLargeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    db.execute(
        "UPDATE users SET avatar_mime = ?, avatar = ? WHERE id = ?",
        (mime, sqlite3.Binary(data), user["id"]),
    )
    db.commit()
    updated = db.execute(
        """
        SELECT id, username, display_name, avatar_mime,
               CASE WHEN avatar IS NOT NULL THEN 1 ELSE 0 END AS has_avatar,
               created_at
        FROM users WHERE id = ?
        """,
        (user["id"],),
    ).fetchone()
    return _user_payload(updated)


@router.delete("/avatar", status_code=status.HTTP_204_NO_CONTENT)
def delete_avatar(
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    user: Annotated[sqlite3.Row, Depends(require_authenticated_user)],
):
    db.execute(
        "UPDATE users SET avatar_mime = NULL, avatar = NULL WHERE id = ?",
        (user["id"],),
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/avatar")
def get_avatar(
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    user: Annotated[sqlite3.Row, Depends(require_authenticated_user)],
):
    row = db.execute(
        "SELECT avatar_mime, avatar FROM users WHERE id = ?",
        (user["id"],),
    ).fetchone()
    if row is None or row["avatar"] is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chưa có ảnh đại diện.",
        )
    return Response(
        content=bytes(row["avatar"]),
        media_type=row["avatar_mime"] or "image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )
