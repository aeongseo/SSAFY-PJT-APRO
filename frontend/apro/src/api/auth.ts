// 어드민 인증 API (INFRA-281).
//
// OAuth2 password flow 표준 — application/x-www-form-urlencoded 본문으로
// username, password 를 전송한다. axios 의 기본 Content-Type 은 json 이라
// FormData 또는 URLSearchParams 로 명시.
import { api } from '@/lib/api';

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
}

export interface WhoAmIResponse {
  username: string;
  role: string;
}

export async function login(username: string, password: string): Promise<LoginResponse> {
  const body = new URLSearchParams();
  body.append('username', username);
  body.append('password', password);

  const { data } = await api.post<LoginResponse>('/auth/login', body, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  });
  return data;
}

export async function whoami(): Promise<WhoAmIResponse> {
  const { data } = await api.get<WhoAmIResponse>('/auth/me');
  return data;
}
