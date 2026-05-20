// 어드민 로봇 목록 페이지.
//
// Overview 의 "로봇 현황" 보다 좀 더 풍부하게 — 상단 summary 통계 (전체/가동/유휴/이탈) +
// 풀 RobotStatusCardLive 그리드. 페어 정보는 카드 그룹화로 시각화.
//
// BE size 제한 없음 (전체 로봇 수가 많지 않다는 가정).
import { useMemo } from 'react';

import { useRobots } from '@/api/robot';
import type { RobotListItem, RobotStatus } from '@/types/api';

import RobotStatusCardLive from './components/RobotStatusCardLive';

interface PairGroup {
  key: string;
  robots: RobotListItem[];
}

export default function RobotsPage() {
  const robotsQuery = useRobots();
  const robots = robotsQuery.data?.items ?? [];

  // 페어 그룹핑 — MapContext 의 로직과 동일.
  // pair_robot_id 자기참조 FK 로 두 로봇이 한 쌍.
  const pairs = useMemo<PairGroup[]>(() => {
    const byId = new Map<number, RobotListItem>();
    for (const r of robots) byId.set(r.robot_id, r);
    const result: PairGroup[] = [];
    const seen = new Set<number>();
    for (const r of robots) {
      if (seen.has(r.robot_id)) continue;
      seen.add(r.robot_id);
      const partner = r.pair_robot_id != null ? byId.get(r.pair_robot_id) : undefined;
      if (partner && !seen.has(partner.robot_id)) {
        seen.add(partner.robot_id);
        const sorted = [r, partner].sort((a, b) => a.robot_id - b.robot_id);
        result.push({
          key: `pair-${sorted[0].robot_id}-${sorted[1].robot_id}`,
          robots: sorted,
        });
      } else {
        result.push({ key: `solo-${r.robot_id}`, robots: [r] });
      }
    }
    return result;
  }, [robots]);

  // Summary 통계 — robot.status (API 응답) 기준. WS 실시간 보다 약간 지연될 수 있지만 OK.
  const summary = useMemo(() => {
    const total = robots.length;
    let active = 0;
    let idle = 0;
    let estop = 0;
    let offline = 0;
    for (const r of robots) {
      const s: RobotStatus = r.status;
      if (s === 'estop') estop++;
      else if (s === 'offline') offline++;
      else if (s === 'idle' || s === 'moving_done' || s === 'lifting_done' || s === 'lowering_done') idle++;
      else active++;
    }
    return { total, active, idle, estop, offline };
  }, [robots]);

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">로봇</h2>
        {robotsQuery.data && (
          <span className="text-sm text-slate-400">총 {summary.total}대</span>
        )}
      </header>

      {robotsQuery.error ? (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-10 text-center">
          <p className="text-slate-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-slate-600">
            GET /robots 엔드포인트가 아직 구현되지 않았습니다.
          </p>
        </div>
      ) : robotsQuery.isLoading ? (
        <p className="text-sm text-slate-500">불러오는 중…</p>
      ) : robots.length === 0 ? (
        <p className="text-sm text-slate-500">등록된 로봇이 없습니다.</p>
      ) : (
        <>
          {/* Summary stat 바 */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <SummaryCell label="가동중" value={summary.active} color="text-sky-400" />
            <SummaryCell label="유휴" value={summary.idle} color="text-slate-300" />
            <SummaryCell label="비상정지" value={summary.estop} color="text-rose-400" />
            <SummaryCell label="오프라인" value={summary.offline} color="text-slate-500" />
          </div>

          {/* 페어 그룹 — 페어는 두 카드를 보더로 묶어 시각적으로 한 쌍임을 표현. */}
          <div className="space-y-4">
            {pairs.map((p) => (
              <PairSection key={p.key} group={p} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function SummaryCell({
  label,
  value,
  color,
}: {
  label: string;
  value: number;
  color: string;
}) {
  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
      <p className="text-xs text-slate-400 mb-1">{label}</p>
      <p className={`text-2xl font-bold tabular-nums ${color}`}>{value}</p>
    </div>
  );
}

function PairSection({ group }: { group: PairGroup }) {
  const isPair = group.robots.length === 2;
  return (
    <div className="relative">
      {isPair && (
        <div className="flex items-baseline gap-2 mb-2 px-1">
          <span className="text-xs text-slate-500">페어</span>
          <span className="text-xs text-slate-400 tabular-nums">
            {group.robots.map((r) => r.robot_code).join(' ↔ ')}
          </span>
        </div>
      )}
      <div
        className={`grid gap-3 ${
          isPair
            ? 'grid-cols-1 lg:grid-cols-2 p-3 rounded-2xl border border-dashed border-slate-700/70 bg-slate-800/30'
            : 'grid-cols-1'
        }`}
      >
        {group.robots.map((r) => (
          <RobotStatusCardLive key={r.robot_id} robot={r} />
        ))}
      </div>
    </div>
  );
}
