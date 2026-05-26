// 백엔드 REST API axios 클라이언트.
//
// 모든 백엔드 라우터는 /api/v1 프리픽스 하에 통일돼 있다 (BE-262).
// dev: Vite proxy 가 /api/* 를 http://localhost:8000 으로 그대로 포워딩
// prod: nginx 가 /api/* 를 백엔드로 라우팅하거나 VITE_API_BASE_URL 환경변수 사용
import axios, { AxiosError } from 'axios';

import { clearAuth, getToken } from '@/hooks/useAuth';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 10_000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ── Request interceptor: Authorization 헤더 자동 첨부 (INFRA-281) ────────────
// localStorage 의 어드민 JWT 토큰을 동기적으로 읽어 모든 요청에 첨부한다.
// 키오스크 경로( /parking/entry, /exit ) 는 BE 가 인증을 요구하지 않으므로
// 토큰이 있어도 무해 (BE 가 무시), 없어도 정상 동작.
api.interceptors.request.use((config) => {
  const token = getToken();
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ── Response interceptor: 글로벌 에러 로깅 + 401 시 토큰 폐기 ────────────────
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const status = error.response?.status;
    const url = `${error.config?.method?.toUpperCase()} ${error.config?.url}`;
    console.error(`[api] ${url} → ${status ?? 'network error'}`, error.response?.data);

    // 만료/위변조 토큰 — 즉시 폐기해 useAuth 가 LoginPage 로 리다이렉트 트리거.
    // 단 로그인 요청 자체의 401 은 폐기 대상 아님 (그저 비번 틀림).
    // 또한 어드민 경로(/admin/*) 밖에서 발생한 401 은 폐기 대상 아님 — 키오스크(/, /kiosk/*)
    // 는 비인증으로 동작하며 admin-only 엔드포인트(INFRA-292)에 닿으면 일상적으로 401 이
    // 난다. 같은 브라우저로 어드민 세션을 공유하는 경우 키오스크 사용 때문에 어드민이
    // 강제 로그아웃되지 않도록.
    const onAdminRoute =
      typeof window !== 'undefined' && window.location.pathname.startsWith('/admin');
    if (
      status === 401 &&
      onAdminRoute &&
      !error.config?.url?.endsWith('/auth/login')
    ) {
      clearAuth();
    }
    return Promise.reject(error);
  },
);

/** 백엔드 FastAPI 의 표준 에러 응답 형식 */
export interface ApiErrorBody {
  detail: string | Array<{ msg: string; loc: (string | number)[] }>;
}

/** AxiosError 의 detail 을 사람이 읽을 수 있는 문자열로 변환한다. */
export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const body = err.response?.data as ApiErrorBody | undefined;
    if (typeof body?.detail === 'string') return body.detail;
    if (Array.isArray(body?.detail)) return body.detail.map((d) => d.msg).join(', ');
    return err.message;
  }
  return err instanceof Error ? err.message : String(err);
}

/**
 * 키오스크 사용자에게 보여줄 친화적 에러 메시지.
 * 기술 메시지(예: "Request failed with status code 502")를 그대로 노출하지 않는다.
 */
export function toUserFriendlyMessage(
  err: unknown,
  fallback = '잠시 후 다시 시도해주세요. 문제가 지속되면 직원에게 문의해주세요.',
): string {
  if (!axios.isAxiosError(err)) {
    return fallback;
  }

  const status = err.response?.status;
  const detail = extractErrorMessage(err);

  // 422: 유효성 검증 실패 (백엔드 Pydantic). 차량번호 형식 문제로 통일.
  if (status === 422) {
    return '차량번호 형식이 올바르지 않습니다.';
  }

  // 404, 409 등 비즈니스 에러는 백엔드 detail 메시지가 한국어로 적절함.
  if (status === 404 || status === 409 || status === 400) {
    return detail || fallback;
  }

  // 5xx 또는 네트워크 에러
  if (!status || status >= 500) {
    return '서버 연결에 문제가 있습니다. 잠시 후 다시 시도해주세요.';
  }

  return detail || fallback;
}
