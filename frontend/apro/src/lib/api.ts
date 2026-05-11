// 백엔드 REST API axios 클라이언트.
//
// dev: Vite proxy 가 /api → http://localhost:8000 로 포워딩 (rewrite 로 /api 제거)
// prod: nginx 가 /api/* 를 백엔드로 라우팅하거나 VITE_API_BASE_URL 환경변수 사용
import axios, { AxiosError } from 'axios';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 10_000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 글로벌 응답 에러 로깅. 운영 단계에서는 toast/Sentry 등으로 교체.
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const status = error.response?.status;
    const url = `${error.config?.method?.toUpperCase()} ${error.config?.url}`;
    console.error(`[api] ${url} → ${status ?? 'network error'}`, error.response?.data);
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
