// 어드민 로그인 페이지 (INFRA-281).
//
// AdminLayout 이 토큰 없으면 본 페이지로 리다이렉트한다. 로그인 성공 후엔
// 원래 가려던 경로로 돌아가거나, 정보 없으면 /admin/overview 로 이동.
import { FormEvent, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { login as loginApi } from '@/api/auth';
import Button from '@/components/ui/Button';
import { useAuth } from '@/hooks/useAuth';
import { toUserFriendlyMessage } from '@/lib/api';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // 로그인 직전 경로 (LoginPage 로 리다이렉트되기 전 위치) — 로그인 성공 후 복귀용.
  // AdminLayout 이 state.from 으로 전달.
  const from = (location.state as { from?: string } | null)?.from ?? '/admin/overview';

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const resp = await loginApi(username, password);
      login(resp.access_token, resp.expires_at);
      navigate(from, { replace: true });
    } catch (err: unknown) {
      setError(toUserFriendlyMessage(err, 'ID 또는 비밀번호가 올바르지 않습니다.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-900 text-white flex items-center justify-center p-6">
      <form
        onSubmit={handleSubmit}
        className="bg-slate-800 border border-slate-700 rounded-2xl p-8 w-full max-w-sm space-y-5"
      >
        <header className="space-y-1">
          <h1 className="text-2xl font-bold">apro 관제 시스템</h1>
          <p className="text-sm text-slate-400">운영자 로그인</p>
        </header>

        <label className="block">
          <span className="text-xs text-slate-400 block mb-1">ID</span>
          <input
            type="text"
            autoFocus
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 outline-none focus:border-sky-500"
            required
          />
        </label>

        <label className="block">
          <span className="text-xs text-slate-400 block mb-1">비밀번호</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 outline-none focus:border-sky-500"
            required
          />
        </label>

        {error && (
          <p className="text-sm text-rose-400 bg-rose-400/10 border border-rose-400/30 rounded-lg p-3">
            {error}
          </p>
        )}

        <Button type="submit" variant="primary" size="md" disabled={submitting} className="w-full">
          {submitting ? '로그인 중…' : '로그인'}
        </Button>
      </form>
    </div>
  );
}
