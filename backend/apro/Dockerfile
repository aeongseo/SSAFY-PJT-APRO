# apro backend prod 이미지 — multi-stage build (INFRA-279).
#
# builder : build-essential + libpq-dev 로 psycopg2 등을 wheel 컴파일.
# runtime : 빌드 결과 wheels + libpq5 (runtime only) 만 가져와 슬림화.
#
# 효과: build-essential / -dev 헤더 / apt cache 가 최종 이미지에 남지 않아
# 약 ~120MB 감축 (1.0GB → 0.88GB 수준). 컨테이너 표면도 줄어 보안 측면 이득.

# ────────────────────────────────────────────────────────────────────────────
# 1) Builder stage — 의존성 wheel 빌드 전용
# ────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

# C 확장 빌드용 도구 — runtime 에는 포함되지 않는다.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# wheel 만 빌드해 /build/wheels/ 에 모은다. runtime stage 가 이걸 그대로 install.
RUN pip wheel --no-cache-dir --wheel-dir /build/wheels -r requirements.txt


# ────────────────────────────────────────────────────────────────────────────
# 2) Runtime stage — 슬림 이미지
# ────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOME=/app

WORKDIR $APP_HOME

# psycopg2 runtime 의존성. -dev 헤더는 빌드 단계에서만 필요했고 여기엔 포함 X.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpq5 \
    && rm -rf /var/lib/apt/lists/*

# builder 에서 만든 wheel 만 가져와 설치 — 네트워크 재접근 없음, 빠름.
COPY --from=builder /build/wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
    && rm -rf /wheels

# 애플리케이션 코드
COPY . .

# 비root 실행 (INFRA-289).
# uid/gid 10001 — 호스트 ubuntu(uid=1000) 와 겹치지 않으면서 표준 OCI 권장 범위.
# /app 소유권 이전 후 USER 전환. root 권한이 필요한 모든 작업(apt, pip install)은
# 이 시점 이전에 완료된다.
RUN groupadd -r --gid 10001 apro \
    && useradd -r --uid 10001 --gid 10001 --shell /usr/sbin/nologin apro \
    && chown -R apro:apro $APP_HOME
USER apro

EXPOSE 8000

# FastAPI prod 실행. --proxy-headers + --forwarded-allow-ips 로 nginx 뒤에서도
# 클라이언트 IP / scheme 을 올바르게 인식 (rate limit, 로그, X-Forwarded-For).
CMD ["uvicorn", "main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--proxy-headers", \
     "--forwarded-allow-ips", "*"]
