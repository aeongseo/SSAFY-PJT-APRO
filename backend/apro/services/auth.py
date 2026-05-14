"""어드민 JWT 인증 (INFRA-281).

단일 admin 계정 + HS256 JWT 토큰 모델.
- 로그인: routers/auth.py 의 POST /api/v1/auth/login 이 본 모듈의 verify_password →
  create_access_token 으로 토큰 발급.
- 보호: 운영자 액션 엔드포인트는 `Depends(require_admin)` 으로 Bearer 토큰을 검증.

환경 변수:
  ADMIN_USERNAME      어드민 로그인 ID
  ADMIN_PASSWORD      어드민 평문 비번 (운영에서는 강한 값 필수)
  SECRET_KEY          JWT 서명 키 (INFRA-275 에서 이미 도입됨)
  JWT_ALGORITHM       기본 HS256
  JWT_EXPIRE_MINUTES  기본 1440 (24시간) — 시연 안정성 우선

키오스크 / GET 류 / WS 는 공개로 둔다 (HANDOFF 참고). 본 모듈은 Depends 만 제공하고
실제 엔드포인트 보호는 각 라우터의 dependencies 리스트에서 결정한다.
"""
from __future__ import annotations

import hmac
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

logger = logging.getLogger(__name__)


# ── 설정 헬퍼 ────────────────────────────────────────────────────────────────
# 모듈 import 시점이 아니라 호출 시점에 env 를 읽는다 (테스트에서 monkeypatch 용이).
def _secret_key() -> str:
    sk = os.getenv("SECRET_KEY", "")
    if not sk or sk == "change-this-in-production":
        # dev 환경에선 경고만, 운영(APP_ENV=production)에선 실패해야 안전.
        if os.getenv("APP_ENV") == "production":
            raise RuntimeError(
                "SECRET_KEY 가 비어있거나 기본값입니다. 운영에서는 반드시 강한 값으로 교체하세요."
            )
        logger.warning("SECRET_KEY 기본값 사용 중 — 운영 배포 전 반드시 교체할 것.")
        return "dev-only-insecure-key"
    return sk


def _algorithm() -> str:
    return os.getenv("JWT_ALGORITHM", "HS256")


def _expire_minutes() -> int:
    return int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))


def _admin_username() -> str:
    return os.getenv("ADMIN_USERNAME", "admin")


def _admin_password() -> str:
    return os.getenv("ADMIN_PASSWORD", "admin")


# ── 토큰 발급 / 검증 ──────────────────────────────────────────────────────────


def verify_credentials(username: str, password: str) -> bool:
    """단일 admin 계정 매칭. 타이밍 공격 대비 hmac.compare_digest 사용."""
    return (
        hmac.compare_digest(username, _admin_username())
        and hmac.compare_digest(password, _admin_password())
    )


def create_access_token(username: str) -> tuple[str, datetime]:
    """JWT access token 발급. 반환: (token, expires_at).

    payload:
      sub  : username
      exp  : 만료 시각 (UNIX timestamp, UTC)
      iat  : 발급 시각
      role : "admin" (확장 대비 — 향후 role 분리 시 사용)
    """
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=_expire_minutes())
    payload = {
        "sub": username,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "role": "admin",
    }
    token = jwt.encode(payload, _secret_key(), algorithm=_algorithm())
    return token, exp


def decode_token(token: str) -> dict:
    """JWT 검증 + 페이로드 반환. 만료/위변조 시 jwt 예외 발생."""
    return jwt.decode(token, _secret_key(), algorithms=[_algorithm()])


# ── FastAPI Depends ──────────────────────────────────────────────────────────
# tokenUrl 은 Swagger UI 의 "Authorize" 버튼이 로그인 호출 시 사용한다.
# 실제 라우팅 prefix(/api/v1/auth/login) 와 일치시켜야 자동 인증 흐름이 동작.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


class AdminPrincipal:
    """현재 인증된 운영자 정보. 향후 사용자별 권한 분리 시 확장 가능."""

    __slots__ = ("username", "role")

    def __init__(self, username: str, role: str) -> None:
        self.username = username
        self.role = role


async def require_admin(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> AdminPrincipal:
    """admin 권한이 필요한 엔드포인트의 dependency.

    실패 케이스:
      - 헤더 누락 / 형식 오류 → OAuth2PasswordBearer 가 자동 401
      - 만료된 토큰      → 401 + WWW-Authenticate
      - 위변조 / 잘못된 키 → 401
      - role != admin    → 403 (확장 대비)
    """
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="유효하지 않은 토큰입니다.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="토큰이 만료되었습니다. 다시 로그인하세요.",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        )
    except jwt.PyJWTError:
        raise credentials_exc

    username = payload.get("sub")
    role = payload.get("role")
    if not username or role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="어드민 권한이 필요합니다.",
        )
    return AdminPrincipal(username=username, role=role)
