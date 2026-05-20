import { Lock, LogIn, LogOut } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { useSlots } from '@/api/slot';
import Button from '@/components/ui/Button';

export default function KioskHome() {
  const navigate = useNavigate();
  // 키오스크 lite UI — 빈자리 현황 (INFRA-294).
  // GET /slots 는 public 이므로 키오스크가 인증 없이 호출 가능 (INFRA-292 정책 일치).
  const { data: slots } = useSlots();
  const available = slots?.total_available;
  const total = slots?.total_slots;
  const isFull = available != null && available === 0;

  // 키오스크 단말 분위기 — 좌상단 실시간 시각.
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col items-center justify-center p-8 relative">
      {/* 좌상단 실시간 시각 */}
      <div className="absolute top-6 left-8 text-slate-500">
        <div className="text-sm">
          {now.toLocaleDateString('ko-KR', {
            year: 'numeric',
            month: 'long',
            day: 'numeric',
            weekday: 'short',
          })}
        </div>
        <div className="text-2xl font-bold tabular-nums text-slate-700">
          {now.toLocaleTimeString('ko-KR', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false,
          })}
        </div>
      </div>

      <h1 className="text-5xl font-bold mb-4">apro 주차장</h1>
      <p className="text-slate-500 mb-8 text-lg">진행할 작업을 선택해주세요</p>

      {/* 빈자리 현황 */}
      <div className="mb-12 flex gap-12 items-end">
        <div className="text-center">
          <div className={`text-6xl font-bold tabular-nums ${
            isFull ? 'text-rose-600' : 'text-emerald-600'
          }`}>
            {available ?? '--'}
          </div>
          <div className="text-sm text-slate-500 mt-2">빈 자리</div>
        </div>
        <div className="text-center">
          <div className="text-3xl font-bold text-slate-400 tabular-nums">
            / {total ?? '--'}
          </div>
          <div className="text-sm text-slate-400 mt-2">전체</div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-8 w-full max-w-3xl">
        {/* 입차 — primary (filled sky) */}
        <Button
          size="xl"
          variant="primary"
          onClick={() => navigate('/kiosk/entry')}
          disabled={isFull}
          className="h-48 flex-col gap-3 bg-sky-600 hover:bg-sky-700 shadow-lg shadow-sky-600/20"
        >
          <LogIn className="w-12 h-12" aria-hidden="true" strokeWidth={1.75} />
          <span>{isFull ? '만차' : '입차'}</span>
        </Button>
        {/* 출차 — outline (라이트 톤에서 secondary 의 무거운 회색 대신 화이트+보더) */}
        <Button
          size="xl"
          variant="secondary"
          onClick={() => navigate('/kiosk/exit')}
          className="h-48 flex-col gap-3 bg-white hover:bg-slate-100 text-slate-900 border-2 border-slate-200 shadow-md"
        >
          <LogOut className="w-12 h-12" aria-hidden="true" strokeWidth={1.75} />
          <span>출차</span>
        </Button>
      </div>

      {/* 운영자 진입 — 키오스크 단말 자체가 어드민 콘솔도 겸할 수 있도록 작게 노출 (INFRA-294). */}
      <Link
        to="/admin"
        className="absolute bottom-4 right-6 inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-700 underline-offset-4 hover:underline transition-colors"
      >
        <Lock className="w-3.5 h-3.5" aria-hidden="true" />
        관리자
      </Link>
    </div>
  );
}
