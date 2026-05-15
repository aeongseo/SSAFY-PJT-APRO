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
    # 잘못된 키로 발급된 토큰 — 검증 키(test-key-only) 와 다르므로 시그니처 검증 실패가 보장된다.
    # (이전엔 token 의 마지막 1글자만 토글했는데 base64url 마지막 문자의 하위 2비트는
    #  패딩이라 실제 시그니처 바이트가 동일해질 수 있어 flaky 했다.)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "admin",
        "role": "admin",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    tampered = jwt.encode(payload, "different-key", algorithm="HS256")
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


# ── bcrypt 해시 검증 경로 (INFRA-289 / INFRA-295) ────────────────────────────
# 기존 test_verify_credentials_* 는 dev 평문 fallback 경로만 탔다. bcrypt 해시
# 경로가 깨져도 발견 못 했기 때문에 (INFRA-289 hotfix 사례) 두 경로 모두 회귀
# 안전망에 포함시킨다.


def _make_bcrypt_hash(plain: str) -> str:
    """테스트용 bcrypt 해시 1회 생성. rounds 4 로 낮춰 속도 우선."""
    from passlib.context import CryptContext

    return CryptContext(schemes=["bcrypt"], bcrypt__default_rounds=4).hash(plain)


def test_verify_credentials_bcrypt_hash_success(monkeypatch):
    """ADMIN_PASSWORD_HASH 가 있을 때 정확한 평문은 True."""
    h = _make_bcrypt_hash("real-password")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", h)
    assert auth_module.verify_credentials("admin", "real-password") is True


def test_verify_credentials_bcrypt_hash_wrong_password(monkeypatch):
    """ADMIN_PASSWORD_HASH 가 있을 때 잘못된 평문은 False (평문 ADMIN_PASSWORD fallback 안 함)."""
    h = _make_bcrypt_hash("real-password")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", h)
    monkeypatch.setenv("ADMIN_PASSWORD", "secret")  # fallback 값 — 무시되어야 함
    assert auth_module.verify_credentials("admin", "secret") is False
    assert auth_module.verify_credentials("admin", "wrong") is False


def test_verify_credentials_bcrypt_hash_takes_precedence_over_plaintext(monkeypatch):
    """해시가 설정되어 있으면 평문 ADMIN_PASSWORD 는 절대 시도되지 않는다."""
    h = _make_bcrypt_hash("hash-pw")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", h)
    monkeypatch.setenv("ADMIN_PASSWORD", "plain-pw")
    # 해시는 hash-pw, 평문은 plain-pw — 둘이 일치하지 않을 때 해시만 보고 판정.
    assert auth_module.verify_credentials("admin", "hash-pw") is True
    assert auth_module.verify_credentials("admin", "plain-pw") is False


def test_verify_credentials_corrupted_hash_returns_false(monkeypatch):
    """해시 포맷이 깨졌으면 (.env 잘못 채운 경우) verify 가 False 로 잠근다."""
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", "this-is-not-a-valid-bcrypt-hash")
    assert auth_module.verify_credentials("admin", "anything") is False


def test_verify_credentials_production_without_hash_raises(monkeypatch):
    """APP_ENV=production + 해시 누락이면 RuntimeError — 평문 fallback 자동 침투 차단."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("ADMIN_PASSWORD_HASH", raising=False)
    monkeypatch.setenv("ADMIN_PASSWORD", "anything")
    with pytest.raises(RuntimeError):
        auth_module.verify_credentials("admin", "anything")


def test_verify_credentials_dev_plaintext_fallback_with_warning(monkeypatch):
    """APP_ENV != production + 해시 누락이면 평문 ADMIN_PASSWORD fallback 동작 (dev 호환)."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("ADMIN_PASSWORD_HASH", raising=False)
    monkeypatch.setenv("ADMIN_PASSWORD", "dev-pw")
    assert auth_module.verify_credentials("admin", "dev-pw") is True
    assert auth_module.verify_credentials("admin", "wrong") is False


# ── validate_auth_config — 부팅 시 사전 검증 (INFRA-295) ─────────────────────


def test_validate_auth_config_dev_passes_without_hash(monkeypatch):
    """dev 환경 + 해시 없음 → 경고만, 예외 X."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("ADMIN_PASSWORD_HASH", raising=False)
    auth_module.validate_auth_config()  # 예외 없으면 통과


def test_validate_auth_config_production_raises_when_hash_missing(monkeypatch):
    """production 환경 + 해시 누락 → RuntimeError."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("ADMIN_PASSWORD_HASH", raising=False)
    with pytest.raises(RuntimeError):
        auth_module.validate_auth_config()


def test_validate_auth_config_production_raises_on_invalid_hash_format(monkeypatch):
    """해시처럼 보이지만 bcrypt 포맷 아님 → production 에서 RuntimeError."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", "<1)의 $2b$12$... 통째로>")  # 자리표시자 흔한 실수
    with pytest.raises(RuntimeError):
        auth_module.validate_auth_config()


def test_validate_auth_config_production_passes_with_valid_hash(monkeypatch):
    h = _make_bcrypt_hash("real")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", h)
    auth_module.validate_auth_config()  # 통과


def test_validate_auth_config_production_warns_when_plaintext_present(monkeypatch, caplog):
    """production + 해시 정상 + 평문도 잔존 → WARNING (정리 권장)."""
    import logging

    h = _make_bcrypt_hash("real")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", h)
    monkeypatch.setenv("ADMIN_PASSWORD", "leftover-plaintext")
    with caplog.at_level(logging.WARNING):
        auth_module.validate_auth_config()
    assert any("평문" in rec.message for rec in caplog.records)


def test_require_admin_401_on_tampered_signature():
    # 잘못된 키로 발급 → 시그니처 검증 실패 → 401 (test_decode_token_rejects_tampered 와 동일 사유).
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "admin",
        "role": "admin",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    tampered = jwt.encode(payload, "different-key", algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(auth_module.require_admin(token=tampered))
    assert exc.value.status_code == 401
