"""인증 단위 테스트 (INFRA-281).

대상:
  - services.auth.create_access_token / decode_token
  - services.auth.verify_credentials
  - services.auth.require_admin (만료/위변조/role 분기)
  - routers.auth.login / whoami
"""
import asyncio
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException

from services import auth as auth_module


# ── 헬퍼 ─────────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _admin_env(monkeypatch):
    """모든 테스트에서 안정된 ENV 사용 (실 .env 영향 제거)."""
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret")
    monkeypatch.setenv("SECRET_KEY", "test-key-only")
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "60")
    monkeypatch.setenv("APP_ENV", "development")


# ── verify_credentials ──────────────────────────────────────────────────────


def test_verify_credentials_success():
    assert auth_module.verify_credentials("admin", "secret") is True


def test_verify_credentials_wrong_password():
    assert auth_module.verify_credentials("admin", "wrong") is False


def test_verify_credentials_wrong_username():
    assert auth_module.verify_credentials("notadmin", "secret") is False


# ── token lifecycle ─────────────────────────────────────────────────────────


def test_create_access_token_payload():
    token, exp = auth_module.create_access_token("admin")
    payload = auth_module.decode_token(token)
    assert payload["sub"] == "admin"
    assert payload["role"] == "admin"
    # exp 가 미래 시점
    assert exp > datetime.now(timezone.utc)


def test_decode_token_rejects_tampered():
    token, _ = auth_module.create_access_token("admin")
    # 마지막 글자 1개 바꿔서 서명 검증 실패
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(jwt.PyJWTError):
        auth_module.decode_token(tampered)


def test_decode_token_rejects_expired(monkeypatch):
    # 직접 음수 만료 토큰 생성 — env 변경 없이도 만들 수 있다.
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "admin",
        "role": "admin",
        "iat": int((now - timedelta(hours=2)).timestamp()),
        "exp": int((now - timedelta(hours=1)).timestamp()),
    }
    token = jwt.encode(payload, "test-key-only", algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        auth_module.decode_token(token)


# ── require_admin ────────────────────────────────────────────────────────────


def test_require_admin_returns_principal_on_valid_token():
    token, _ = auth_module.create_access_token("admin")
    principal = asyncio.run(auth_module.require_admin(token=token))
    assert principal.username == "admin"
    assert principal.role == "admin"


def test_require_admin_401_on_expired():
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "admin",
        "role": "admin",
        "iat": int((now - timedelta(hours=2)).timestamp()),
        "exp": int((now - timedelta(hours=1)).timestamp()),
    }
    token = jwt.encode(payload, "test-key-only", algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(auth_module.require_admin(token=token))
    assert exc.value.status_code == 401


def test_require_admin_403_when_role_not_admin():
    # role 이 다른 토큰을 직접 발급해 require_admin 통과 못 함을 검증.
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "viewer",
        "role": "viewer",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    token = jwt.encode(payload, "test-key-only", algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(auth_module.require_admin(token=token))
    assert exc.value.status_code == 403


def test_require_admin_401_on_tampered_signature():
    token, _ = auth_module.create_access_token("admin")
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(auth_module.require_admin(token=tampered))
    assert exc.value.status_code == 401
