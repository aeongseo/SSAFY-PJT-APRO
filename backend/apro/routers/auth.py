"""인증 라우터 (INFRA-281).

POST /api/v1/auth/login : 어드민 계정으로 JWT access token 발급.
GET  /api/v1/auth/me    : 현재 토큰의 보유자 정보 (디버깅 / FE 권한 표시용).
"""
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel

from services.auth import (
    AdminPrincipal,
    create_access_token,
    require_admin,
    verify_credentials,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _mask_username(name: str) -> str:
    """로그용 username 마스킹. 앞 1글자 + *** 형태."""
    if not name:
        return "(empty)"
    return name[0] + "***"


# ── 응답 스키마 ──────────────────────────────────────────────────────────────


class LoginResponse(BaseModel):
    """OAuth2 password flow 표준 응답.

    FE 의 axios interceptor 가 `Authorization: Bearer ${access_token}` 형식으로
    이후 모든 요청에 첨부한다. expires_at 은 토큰 만료 임박을 FE 가 미리 감지해
    재로그인 유도 / refresh 처리하기 위한 보조 정보.
    """

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class WhoAmIResponse(BaseModel):
    username: str
    role: str


# ── 엔드포인트 ────────────────────────────────────────────────────────────────


@router.post("/login", response_model=LoginResponse)
def login(form: OAuth2PasswordRequestForm = Depends()):
    """어드민 로그인 → JWT access token 발급.

    Swagger UI 의 "Authorize" 버튼이 이 엔드포인트를 호출하므로 응답 포맷은
    OAuth2 표준 (access_token / token_type) 을 따른다.

    실패 시 401 — 사용자/비번 유효성 차이를 외부에 노출하지 않기 위해 같은 메시지.
    """
    if not verify_credentials(form.username, form.password):
        # 정보 노출 최소화: 어떤 필드가 틀렸는지 알려주지 않음.
        # 또 의도적으로 약간의 지연 (HMAC 비교만으로도 충분히 일정 시간) — 별도 sleep 불필요.
        # username 은 마스킹 (앞 1글자 + ***) 해서 로그에 남긴다 — 정상 사용자 식별 불가, 패턴 분석은 가능.
        logger.info("[auth] 로그인 실패 username=%s", _mask_username(form.username))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ID 또는 비밀번호가 올바르지 않습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, expires_at = create_access_token(form.username)
    logger.info("[auth] 로그인 성공 username=%s exp=%s", _mask_username(form.username), expires_at.isoformat())
    return LoginResponse(access_token=token, expires_at=expires_at)


@router.get("/me", response_model=WhoAmIResponse)
def whoami(principal: AdminPrincipal = Depends(require_admin)):
    """현재 토큰의 사용자 정보 반환. 토큰이 살아 있는지 FE 가 확인할 때 사용."""
    return WhoAmIResponse(username=principal.username, role=principal.role)
