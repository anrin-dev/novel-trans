from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import sqlite3

SESSION_COOKIE_NAME = "nt_session"
SESSION_MAX_AGE_SECONDS = 30 * 24 * 60 * 60  # 30 days

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_MAXMEM = 64 * 1024 * 1024


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
        maxmem=_SCRYPT_MAXMEM,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(digest).decode("ascii")
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt_b64}${hash_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, n_str, r_str, p_str, salt_b64, hash_b64 = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        n, r, p = int(n_str), int(r_str), int(p_str)
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(hash_b64.encode("ascii"))
    except (ValueError, TypeError):
        return False

    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=len(expected),
        maxmem=_SCRYPT_MAXMEM,
    )
    return hmac.compare_digest(derived, expected)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def has_account(db: sqlite3.Connection) -> bool:
    row = db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    return row is not None


def create_session(db: sqlite3.Connection, user_id: int) -> str:
    db.execute("DELETE FROM sessions WHERE expires_at <= datetime('now')")
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    db.execute(
        """
        INSERT INTO sessions (token_hash, user_id, expires_at)
        VALUES (?, ?, datetime('now', '+30 days'))
        """,
        (token_hash, user_id),
    )
    db.commit()
    return raw_token


def get_session_user(db: sqlite3.Connection, raw_token: str | None) -> sqlite3.Row | None:
    if not raw_token:
        return None
    token_hash = _hash_token(raw_token)
    row = db.execute(
        """
        SELECT u.id, u.username, u.display_name, u.avatar_mime,
               CASE WHEN u.avatar IS NOT NULL THEN 1 ELSE 0 END AS has_avatar,
               u.created_at
        FROM sessions AS s
        JOIN users AS u ON u.id = s.user_id
        WHERE s.token_hash = ? AND s.expires_at > datetime('now')
        """,
        (token_hash,),
    ).fetchone()
    return row


def delete_session(db: sqlite3.Connection, raw_token: str | None) -> None:
    if not raw_token:
        return
    db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(raw_token),))
    db.commit()


def delete_other_sessions(
    db: sqlite3.Connection,
    user_id: int,
    keep_raw_token: str | None = None,
) -> None:
    if keep_raw_token:
        db.execute(
            "DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
            (user_id, _hash_token(keep_raw_token)),
        )
    else:
        db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    db.commit()
