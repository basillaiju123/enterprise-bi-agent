from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from src.security.auth import get_current_user
from src.api import _register_thread_owner, _user_owns_thread


def test_supabase_app_metadata_role_is_trusted(monkeypatch):
    monkeypatch.setattr(
        "src.security.auth._decode_supabase_token",
        lambda token: {
            "sub": "user-123",
            "app_metadata": {"role": "analyst"},
            "user_metadata": {"role": "admin"},
        },
    )
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="signed-token",
    )
    user = get_current_user(credentials)
    assert user.user_id == "user-123"
    assert user.role == "analyst"


def test_missing_role_defaults_to_viewer(monkeypatch):
    monkeypatch.setattr(
        "src.security.auth._decode_supabase_token",
        lambda token: {"sub": "user-456", "user_metadata": {"role": "admin"}},
    )
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="signed-token",
    )
    user = get_current_user(credentials)
    assert user.role == "viewer"


def test_missing_bearer_token_is_rejected():
    try:
        get_current_user(None)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("Missing token must be rejected")


def test_approval_thread_is_bound_to_its_owner(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "src.api._THREAD_OWNERS_DB",
        str(tmp_path / "thread-owners.sqlite"),
    )
    _register_thread_owner("thread-1", "user-a")
    assert _user_owns_thread("thread-1", "user-a") is True
    assert _user_owns_thread("thread-1", "user-b") is False
    assert _user_owns_thread("unknown-thread", "user-a") is False
