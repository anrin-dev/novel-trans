from __future__ import annotations

import sqlite3
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.db.database import get_db
from app.services.auth import SESSION_COOKIE_NAME, get_session_user, has_account


def require_session(
    request: Request,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
) -> sqlite3.Row | None:
    """Allow access freely when no local account exists; otherwise require a valid session cookie."""
    if not has_account(db):
        return None
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = get_session_user(db, token)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cần đăng nhập",
        )
    return user


def require_authenticated_user(
    request: Request,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
) -> sqlite3.Row:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = get_session_user(db, token)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cần đăng nhập",
        )
    return user
