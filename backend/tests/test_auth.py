import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.services import auth


class FakeJwksClient:
    def get_signing_key_from_jwt(self, token):
        assert token == "supabase-access-token"
        return type("SigningKey", (), {"key": "public-key"})()


def test_current_user_uses_supabase_jwks_and_verified_subject(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(auth.settings, "require_auth", True)
    monkeypatch.setattr(auth.settings, "app_env", "development")
    monkeypatch.setattr(auth, "_jwks_client", lambda _url: FakeJwksClient())
    monkeypatch.setattr(auth.jwt, "decode", lambda *_args, **_kwargs: {"sub": "account-123"})
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="supabase-access-token",
    )
    assert auth.current_user_id(credentials) == "account-123"


def test_current_user_rejects_missing_token_when_auth_is_required(monkeypatch):
    monkeypatch.setattr(auth.settings, "require_auth", True)
    monkeypatch.setattr(auth.settings, "supabase_url", "https://example.supabase.co")
    with pytest.raises(HTTPException) as missing_token:
        auth.current_user_id(None)
    assert missing_token.value.status_code == 401


def test_current_user_rejects_invalid_supabase_token(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(auth.settings, "require_auth", True)
    monkeypatch.setattr(auth.settings, "app_env", "development")
    monkeypatch.setattr(auth, "_jwks_client", lambda _url: FakeJwksClient())
    monkeypatch.setattr(
        auth.jwt,
        "decode",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(auth.jwt.InvalidTokenError()),
    )
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="supabase-access-token",
    )
    with pytest.raises(HTTPException) as invalid_token:
        auth.current_user_id(credentials)
    assert invalid_token.value.status_code == 401


def test_current_user_uses_local_scope_when_auth_is_not_configured(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "")
    monkeypatch.setattr(auth.settings, "require_auth", False)
    monkeypatch.setattr(auth.settings, "app_env", "development")
    assert auth.current_user_id(None) == "local"


def test_auth_required_without_supabase_url_is_a_configuration_error(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "")
    monkeypatch.setattr(auth.settings, "require_auth", True)
    monkeypatch.setattr(auth.settings, "app_env", "development")
    with pytest.raises(HTTPException) as missing_token:
        auth.current_user_id(
            HTTPAuthorizationCredentials(
                scheme="Bearer",
                credentials="supabase-access-token",
            )
        )
    assert missing_token.value.status_code == 503
