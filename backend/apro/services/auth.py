"""어드민 JWT 인증 (INFRA-281).

단일 admin 계정 + HS256 JWT 토큰 모델.
- 로그인: routers/auth.py 의 POST /api/v1/auth/login 이 본 모듈의 verify_password →
  create_access_token 으로 토큰 발급.
- 보호: 운영자 액션 엔드포인트는 `Depends(require_admin)` 으로 Bearer 토큰을 검증.

환경 변수:
  ADMIN_USERNAME       어드민 로그인 ID
  ADMIN_PASSWORD_HASH  bcrypt 해시 (운영 필수). 평문은 저장하지 않는다.
  ADMIN_PASSWORD       (dev only) 평문 비번. 해시가 비어 있을 때만 fallback.
  SECRET_KEY           JWT 서명 키 (INFRA-275 에서 이미 도입됨)
  JWT_ALGORITHM        기본 HS256
  JWT_EXPIRE_MINUTES   기본 1440 (24시간) — 시연 안정성 우선
  APP_ENV              "production" 이면 SECRET_KEY 와 ADMIN_PASSWORD_HASH 누락 시 즉시 RuntimeError

키오스크 / GET 류 / WS 는 공개로 둔다 (HANDOFF 참고). 본 모듈은 Depends 만 제공하고
실제 엔드포인트 보호는 각 라우터의 dependencies 리스트에서 결정한다.

INFRA-289 변경:
  - 평문 비교 + admin/admin fallback 제거 → bcrypt 해시 검증
  - production 환경에서 ADMIN_PASSWORD_HASH 누락 시 RuntimeError
  - dev 한정 평문 fallback 은 경고 1회 출력 후 동작 (해시 미설정 환경 호환용)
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
from passlib.context import CryptContext

logger = logging.getLogger(__name__)

# bcrypt rounds 는 passlib 기본값(12) 사용 — 시연 환경 부하 무시 가능 수준.
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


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


def _admin_password_hash() -> str | None:
    """bcrypt 해시 (정상). 없으면 None — 호출부에서 평문 fallback 또는 거부 결정."""
    h = os.getenv("ADMIN_PASSWORD_HASH", "").strip()
    return h or None


def _is_production() -> bool:
    return os.getenv("APP_ENV") == "production"


# ── 토큰 발급 / 검증 ──────────────────────────────────────────────────────────


def verify_credentials(username: str, password: str) -> bool:
    """단일 admin 계정 매칭.

    1) username 은 hmac.compare_digest 로 비교 (타이밍 공격 차단).
    2) password 는 bcrypt 해시(ADMIN_PASSWORD_HASH) 검증이 우선.
    3) 해시가 없고 production 이면 RuntimeError — 평문 fallback 금지.
    4) 해시가 없고 dev 면 평문 ADMIN_PASSWORD 와 비교 (경고 로그 1회).
    """
    if not hmac.compare_digest(username, _admin_username()):
        return False

    h = _admin_password_hash()
    if h is not None:
        try:
            return _pwd_context.verify(password, h)
        except Exception:
            # 해시 포맷 깨졌을 때 — 운영자가 .env 잘못 채운 경우. 잠금.
            logger.error("ADMIN_PASSWORD_HASH 검증 중 오류 — 해시 포맷 확인 필요")
            return False

    if _is_production():
        raise RuntimeError(
            "ADMIN_PASSWORD_HASH 가 설정되지 않았습니다. 운영에서는 bcrypt 해시 필수."
        )

    plaintext = os.getenv("ADMIN_PASSWORD", "")
    if not plaintext:
        logger.warning("[auth] ADMIN_PASSWORD_HASH/ADMIN_PASSWORD 둘 다 비어 있음 — 어떤 로그인도 실패합니다.")
        return False
    logger.warning("[auth] 평문 ADMIN_PASSWORD fallback 사용 — dev 한정. 운영 전 해시로 교체할 것.")
    return hmac.compare_digest(password, plaintext)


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


def verify_ws_token(token: str | None) -> AdminPrincipal | None:
    """WebSocket 핸드셰이크용 토큰 검증 (INFRA-292).

    브라우저 WebSocket API 는 Authorization 헤더를 보낼 수 없으므로 query
    파라미터(`?token=<jwt>`) 로 전달받아 검증한다. require_admin 과 동일한
    JWT 검증 로직을 재사용하되, 실패 시 예외 대신 None 을 반환해 호출부가
    websocket.close(code=4401) 로 핸드셰이크를 거절할 수 있게 한다.
    """
    if not token:
        return None
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        return None
    username = payload.get("sub")
    role = payload.get("role")
    if not username or role != "admin":
        return None
    return AdminPrincipal(username=username, role=role)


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
