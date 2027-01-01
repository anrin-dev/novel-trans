import pytest
from fastapi import HTTPException, Request, Response

from app.api.auth import (
    ChangePasswordRequest,
    LoginRequest,
    SetupRequest,
    auth_status,
    change_password,
    login,
    logout,
    setup_account,
)
from app.api.deps import require_session
from app.services.auth import SESSION_COOKIE_NAME


def _make_request(cookie_token: str | None = None) -> Request:
    headers = []
    if cookie_token:
        headers.append((b"cookie", f"{SESSION_COOKIE_NAME}={cookie_token}".encode("ascii")))
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers})


def _extract_cookie_token(response: Response) -> str | None:
    set_cookie = response.headers.get("set-cookie", "")
    prefix = f"{SESSION_COOKIE_NAME}="
    if prefix not in set_cookie:
        return None
    part = set_cookie.split(prefix, 1)[1]
    return part.split(";", 1)[0]


def test_auth_lifecycle_and_backward_compatibility(test_db):
    # No account yet -> workspace stays open
    anon_req = _make_request()
    assert auth_status(anon_req, db=test_db) == {
        "has_account": False,
        "authenticated": False,
        "user": None,
    }
    assert require_session(anon_req, db=test_db) is None

    # Setup creates account, hashes password, and sets session cookie
    setup_resp = Response()
    setup_body = setup_account(
        SetupRequest(
            username="hoanganh",
            display_name="Hoàng Anh",
            password="strong-password-1",
        ),
        setup_resp,
        db=test_db,
    )
    assert setup_body["authenticated"] is True
    assert setup_body["user"]["display_name"] == "Hoàng Anh"
    token1 = _extract_cookie_token(setup_resp)
    assert token1

    stored_hash = test_db.execute(
        "SELECT password_hash FROM users WHERE username = 'hoanganh'"
    ).fetchone()[0]
    assert stored_hash != "strong-password-1"
    assert stored_hash.startswith("scrypt$")

    # Second setup rejected
    with pytest.raises(HTTPException) as err:
        setup_account(
            SetupRequest(
                username="other",
                display_name="Other",
                password="another-password",
            ),
            Response(),
            db=test_db,
        )
    assert err.value.status_code == 409

    # Valid cookie passes require_session; missing cookie gets 401
    assert require_session(_make_request(token1), db=test_db)["username"] == "hoanganh"
    with pytest.raises(HTTPException) as err:
        require_session(_make_request(), db=test_db)
    assert err.value.status_code == 401

    st = auth_status(_make_request(), db=test_db)
    assert st["has_account"] is True
    assert st["authenticated"] is False

    # Wrong password rejected
    with pytest.raises(HTTPException) as err:
        login(
            LoginRequest(username="hoanganh", password="wrong"),
            Response(),
            db=test_db,
        )
    assert err.value.status_code == 401

    # Second login creates another session
    login_resp = Response()
    login(
        LoginRequest(username="hoanganh", password="strong-password-1"),
        login_resp,
        db=test_db,
    )
    token2 = _extract_cookie_token(login_resp)
    assert token2 and token2 != token1
    assert require_session(_make_request(token2), db=test_db) is not None

    # Password change keeps token1 and invalidates token2
    user_row = require_session(_make_request(token1), db=test_db)
    change_password(
        ChangePasswordRequest(
            current_password="strong-password-1",
            new_password="new-strong-password-2",
        ),
        _make_request(token1),
        db=test_db,
        user=user_row,
    )
    assert require_session(_make_request(token1), db=test_db) is not None
    with pytest.raises(HTTPException) as err:
        require_session(_make_request(token2), db=test_db)
    assert err.value.status_code == 401

    # Logout clears token1
    logout_resp = Response()
    logout(_make_request(token1), logout_resp, db=test_db)
    with pytest.raises(HTTPException) as err:
        require_session(_make_request(token1), db=test_db)
    assert err.value.status_code == 401
