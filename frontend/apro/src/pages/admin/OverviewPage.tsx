// 어드민 개요 — 관제실 대기화면 성격.
//
// 데이터 카드 4개 + 최근 이벤트 리스트.
// 예영 BE 미구현 항목(로봇, 긴급 로그)은 Contract-first 로 시도하고 실패 시 placeholder.
import { useMemo } from 'react';

import { useEmergencyLogs } from '@/api/emergency';
import { useRecords } from '@/api/record';
import { useRobots } from '@/api/robot';
import { useSlots } from '@/api/slot';

import { FALLBACK_ROBOTS } from '@/constants/robots';

import HourlyEntriesChart from './components/HourlyEntriesChart';
import RecentEvents from './components/RecentEvents';
import RobotStatusCardLive from './components/RobotStatusCardLive';
import StatCard from './components/StatCard';
import SystemHealthCard from './components/SystemHealthCard';

/** 오늘 0시 (KST) 의 ISO 8601 문자열. */
function todayStartIso(): string {
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  return now.toISOString();
}

export default function OverviewPage() {
  const slotsQuery = useSlots();
  const todayIso = useMemo(() => todayStartIso(), []);
  const todayEntriesQuery = useRecords({ date_from: todayIso, size: 1 });
  const robotsQuery = useRobots();
  const emergencyQuery = useEmergencyLogs({ resolved: false });

  // 슬롯 사용 통계
  const slotUsed = slotsQuery.data
    ? slotsQuery.data.total_slots - slotsQuery.data.total_available
    : 0;
  const slotTotal = slotsQuery.data?.total_slots ?? 0;
  const slotProgress = slotTotal > 0 ? slotUsed / slotTotal : 0;

  // 활성 로봇 (status !== 'idle' && status !== 'estop')
  const activeRobots = robotsQuery.data?.items.filter(
    (r) => r.status !== 'idle' && r.status !== 'estop',
  ).length;
  const totalRobots = robotsQuery.data?.items.length;

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">개요</h2>
        <span className="inline-flex items-center gap-2 text-xs text-slate-500">
          <span className="relative flex w-2 h-2">
            <span className="absolute inline-flex w-full h-full rounded-full bg-emerald-400 opacity-60 animate-ping" />
            <span className="relative inline-flex w-2 h-2 rounded-full bg-emerald-400" />
          </span>
          자동 새로고침
        </span>
      </header>

      {/* 데이터 카드 4개 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="슬롯 사용"
          value={slotUsed}
          suffix={`/ ${slotTotal}`}
          progress={slotProgress}
          state={
            slotsQuery.isLoading ? 'loading' : slotsQuery.error ? 'error' : 'normal'
          }
        />
        <StatCard
          label="활성 로봇"
          value={activeRobots ?? 0}
          suffix={totalRobots != null ? `/ ${totalRobots}` : undefined}
          state={
            robotsQuery.isLoading ? 'loading' : robotsQuery.error ? 'error' : 'normal'
          }
        />
        <StatCard
          label="오늘 입차"
          value={todayEntriesQuery.data?.total ?? 0}
          suffix="건"
          state={
            todayEntriesQuery.isLoading
              ? 'loading'
              : todayEntriesQuery.error
                ? 'error'
                : 'normal'
          }
        />
        <StatCard
          label="미해결 긴급"
          value={emergencyQuery.data?.items.length ?? 0}
          suffix="건"
          state={
            emergencyQuery.isLoading
              ? 'loading'
              : emergencyQuery.error
                ? 'error'
                : 'normal'
          }
        />
      </div>

      {/* 상황 인지 — 시스템 헬스 (1/3) + 로봇 현황 (각 1/3). 로봇 카드에 활성 태스크/배터리/heartbeat 모두 통합. */}
      <section>
        <h3 className="text-base font-semibold text-white mb-3">로봇 현황</h3>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <SystemHealthCard />
          {(robotsQuery.data?.items ?? FALLBACK_ROBOTS).map((r) => (
            <RobotStatusCardLive key={r.robot_id} robot={r} />
          ))}
        </div>
      </section>

      {/* 트렌드 — 시간대별 입출차 (2/3) + 최근 이벤트 (1/3) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2">
          <HourlyEntriesChart />
        </div>
        <RecentEvents />
      </div>
    </div>
  );
}
