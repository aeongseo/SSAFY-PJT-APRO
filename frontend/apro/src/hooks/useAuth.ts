// 어드민 JWT 토큰 관리 훅 (INFRA-281).
//
// localStorage 에 token + expiresAt 을 저장하고, 만료가 임박했거나 401 응답을
// 받으면 자동 로그아웃 처리. AdminLayout 에서 토큰 없으면 LoginPage 로 리다이렉트.
//
// 키오스크는 인증 미적용 — 본 훅은 어드민 영역에서만 사용한다.
import { useCallback, useEffect, useState } from 'react';

const TOKEN_KEY = 'apro.auth.token';
const EXPIRES_KEY = 'apro.auth.expiresAt';

export interface AuthState {
  token: string | null;
  /** ISO 8601 만료 시각. null 이면 토큰 없음. */
  expiresAt: string | null;
}

function readState(): AuthState {
  if (typeof window === 'undefined') return { token: null, expiresAt: null };
  const token = window.localStorage.getItem(TOKEN_KEY);
  const expiresAt = window.localStorage.getItem(EXPIRES_KEY);
  // 만료된 토큰은 즉시 폐기 — 컴포넌트가 깨진 토큰을 사용하지 않게 한다.
  if (token && expiresAt && new Date(expiresAt).getTime() <= Date.now()) {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(EXPIRES_KEY);
    return { token: null, expiresAt: null };
  }
  return { token, expiresAt };
}

/**
 * 외부 (axios interceptor / 다른 탭) 에서 토큰을 갱신하거나 폐기했을 때,
 * 본 훅을 사용 중인 컴포넌트들이 즉시 반응할 수 있도록 storage 이벤트 + custom
 * 이벤트를 같이 청취한다.
 */
const AUTH_CHANGED_EVENT = 'apro:auth-changed';

function broadcastChange() {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
}

export function setAuth(token: string, expiresAt: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(EXPIRES_KEY, expiresAt);
  broadcastChange();
}

export function clearAuth(): void {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(EXPIRES_KEY);
  broadcastChange();
}

/** axios interceptor 가 동기적으로 토큰을 읽어야 할 때 — 훅 외부에서 사용. */
export function getToken(): string | null {
  return readState().token;
}

export function useAuth() {
  const [state, setState] = useState<AuthState>(readState);

  useEffect(() => {
    const sync = () => setState(readState());
    window.addEventListener(AUTH_CHANGED_EVENT, sync);
    window.addEventListener('storage', sync);
    return () => {
      window.removeEventListener(AUTH_CHANGED_EVENT, sync);
      window.removeEventListener('storage', sync);
    };
  }, []);

  const login = useCallback((token: string, expiresAt: string) => {
    setAuth(token, expiresAt);
  }, []);

  const logout = useCallback(() => {
    clearAuth();
  }, []);

  return {
    token: state.token,
    expiresAt: state.expiresAt,
    isAuthenticated: state.token != null,
    login,
    logout,
  };
}
