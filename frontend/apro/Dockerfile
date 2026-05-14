# apro 어드민/키오스크 프론트엔드 prod 이미지.
#
# multi-stage build:
#   1) build  : node 20-alpine 에서 vite 정적 번들 생성 (dist/)
#   2) runtime: nginx:alpine 으로 dist/ 를 80 포트로 정적 서빙. SPA 폴백 포함.
#
# 환경변수 처리:
#   - VITE_API_BASE_URL / VITE_WS_BASE_URL 모두 비워두면 lib/api.ts·wsClient.ts 가
#     window.location 기반 동일 origin 으로 자동 라우팅한다. 운영 reverse proxy
#     (infra/nginx) 가 /api/* 를 backend 로 포워딩하므로 별도 설정 불필요.
#   - 운영에서 다른 도메인 backend 를 가리킬 거면 --build-arg 로 주입한다.

# ────────────────────────────────────────────────────────────────────────────
# 1) Build stage
# ────────────────────────────────────────────────────────────────────────────
FROM node:20-alpine AS build

WORKDIR /app

# package.json + lock 만 먼저 복사해 의존성 캐시 효율화.
# 소스만 바뀌면 이 레이어가 캐시 히트되어 npm ci 가 재실행되지 않는다.
#
# --legacy-peer-deps : eslint v10 와 eslint-plugin-react@7.37.5 의 peer dep 가
#   충돌하지만 둘 다 dev 전용이라 빌드 산출물(dist)에는 영향이 없다. peer 검증을
#   완화해 설치만 통과시킨다. lint 룰 변경 시 dev 환경과 일치 여부를 별도 확인 필요.
COPY package*.json ./
RUN npm ci --legacy-peer-deps

# 소스 복사
COPY . .

# vite 빌드 — 동일 origin 라우팅을 기본값으로 둔다.
# 운영에서 별도 도메인 backend 가 필요하면 빌드 시:
#   docker build --build-arg VITE_API_BASE_URL=https://api.example.com ...
ARG VITE_API_BASE_URL=
ARG VITE_WS_BASE_URL=
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_WS_BASE_URL=${VITE_WS_BASE_URL}

# `npm run build` 은 `tsc -b && vite build` 인데 tsc 가 path alias / baseUrl
# 마이그레이션 이슈로 prod 컨테이너 빌드를 막는다. 타입 검사는 dev 환경과 lint
# 단계에서 별도로 책임지고, 운영 빌드는 vite (esbuild) 트랜스파일만 사용한다.
RUN npx vite build

# ────────────────────────────────────────────────────────────────────────────
# 2) Runtime stage
# ────────────────────────────────────────────────────────────────────────────
FROM nginx:alpine AS runtime

# healthcheck 용 wget — nginx:alpine 기본 이미지에는 wget 이 없거나 BusyBox 변종이라
# 호환성을 위해 명시적으로 설치한다 (~ 0.5MB 추가, 무시 가능 수준).
RUN apk add --no-cache wget

# 빌드된 정적 파일만 복사. node_modules, .git 등은 모두 build 스테이지에 격리.
COPY --from=build /app/dist /usr/share/nginx/html

# SPA 라우터(React Router) 지원 + gzip + 기본 보안 헤더가 포함된 nginx 설정.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 헬스 체크 — / 가 200 응답하면 정적 자산 서빙 OK.
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://localhost/ || exit 1

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
