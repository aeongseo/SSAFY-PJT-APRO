// 어드민 리포트 페이지 — 기간 선택 후 주요 KPI / 트렌드 집계.
//
// 데이터 소스: GET /parking/records (date_from/date_to + size=100 페이지네이션) →
// 각 record_id 로 GET /parking/records/{id} 병렬 보강, GET /emergency-logs (전체).
// list 응답은 entry_time/exit_time 을 포함하지 않으므로 detail 호출이 필수
// (BE RecordListItem 스키마: record_id/license_plate/slot_code/parking_status 4개).
// 새 BE 엔드포인트 없이 클라이언트 집계.
//
// 구성
//   - 기간 선택 (오늘 / 7일 / 30일 / 사용자 정의)
//   - 4 KPI 카드 (입차/출차/평균 주차 시간/피크 시간대)
//   - 시간대별 입출차 차트
//   - 슬롯별 사용 빈도 (맵 heatmap)
//   - 긴급 로그 사유별 분포
//
// 한계: BE size 최대 100 → list 1 + detail N(≤100) 호출. 시연 규모 가정.
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { useEmergencyLogs } from '@/api/emergency';
import { fetchRecordsWithDetails, recordsDetailedQueryKey } from '@/api/record';
import { useSlots } from '@/api/slot';
import ParkingMap from '@/components/map/ParkingMap';
import { FULLMAP_MOCK_APRILTAGS } from '@/constants/fullmapMock';
import type { EmergencyReason, RecordDetailResponse } from '@/types/api';

export type Preset = 'today' | '7d' | '30d' | 'custom';

const PRESET_OPTIONS: { value: Preset; label: string }[] = [
  { value: 'today', label: '오늘' },
  { value: '7d', label: '최근 7일' },
  { value: '30d', label: '최근 30일' },
  { value: 'custom', label: '직접 선택' },
];

const REASON_LABEL: Record<EmergencyReason, string> = {
  sensor_error: '센서 오류',
  pair_disconnected: '페어 끊김',
  alignment_failed: '정렬 실패',
  apriltag_timeout: 'AprilTag 타임아웃',
  path_deviation: '경로 이탈',
  manual_stop: '수동 정지',
};

// queryKey 안정성을 위해 to 를 "오늘 끝(23:59:59.999)" 으로 정렬한다.
// "현재 시각" 으로 두면 분/초마다 키가 바뀌어 AdminLayout prefetch 와 캐시가 어긋남.
// 5분 staleTime 내 재진입 시 정확히 같은 캐시 hit 되어야 효과적.
// export — AdminLayout 의 prefetch 가 동일 함수를 호출해 같은 키를 만든다.
export function presetToRange(p: Preset): { from: string; to: string } | null {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const endOfToday = new Date(today);
  endOfToday.setHours(23, 59, 59, 999);
  if (p === 'today') {
    return { from: today.toISOString(), to: endOfToday.toISOString() };
  }
  if (p === '7d') {
    const from = new Date(today);
    from.setDate(from.getDate() - 6);
    return { from: from.toISOString(), to: endOfToday.toISOString() };
  }
  if (p === '30d') {
    const from = new Date(today);
    from.setDate(from.getDate() - 29);
    return { from: from.toISOString(), to: endOfToday.toISOString() };
  }
  return null; // custom — handled by caller
}

export default function ReportsPage() {
  const [preset, setPreset] = useState<Preset>('7d');
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');

  // 기간 → BE 파라미터.
  const range = useMemo(() => {
    if (preset !== 'custom') return presetToRange(preset);
    if (!customFrom || !customTo) return null;
    return {
      from: new Date(`${customFrom}T00:00:00`).toISOString(),
      to: new Date(`${customTo}T23:59:59`).toISOString(),
    };
  }, [preset, customFrom, customTo]);

  // list + 각 record detail 병렬 보강. list 응답에는 entry_time/exit_time 이 없어
  // KPI/차트 계산이 0 으로 떨어지던 버그를 detail 호출로 보강.
  // 단일 페이지 max=100 → detail 도 최대 100 (시연 규모). 그 이상은 BE 집계 endpoint 필요.
  const listParams = useMemo(
    () =>
      range
        ? { date_from: range.from, date_to: range.to, size: 100 }
        : { size: 100 },
    [range],
  );

  // 공유 헬퍼 — AdminLayout prefetch (7d) 와 동일 키. 직렬+throttle 로 BE 보호.
  const { data: recordsData, isLoading } = useQuery({
    queryKey: recordsDetailedQueryKey(listParams),
    queryFn: () => fetchRecordsWithDetails(listParams),
  });
  const records: RecordDetailResponse[] = useMemo(
    () => recordsData?.items ?? [],
    [recordsData?.items],
  );

  // 긴급 로그는 전체 기간 (BE 가 date filter 미지원). 사유별 카운트만 표시.
  const { data: emergencyData } = useEmergencyLogs({ resolved: null });

  // ─── 집계 ─────────────────────────────────────────────────
  // 입차 / 출차 카운트
  const entryCount = records.filter((r) => r.entry_time != null).length;
  const exitCount = records.filter((r) => r.exit_time != null).length;

  // 평균 주차 시간 (분) — entry_time, exit_time 둘 다 있는 행만
  const avgParkingMinutes = useMemo(() => {
    const durations = records
      .filter((r) => r.entry_time && r.exit_time)
      .map((r) => {
        const e = new Date(r.entry_time!).getTime();
        const x = new Date(r.exit_time!).getTime();
        return (x - e) / 60_000;
      });
    if (durations.length === 0) return null;
    const sum = durations.reduce((a, b) => a + b, 0);
    return Math.round(sum / durations.length);
  }, [records]);

  // 시간대별 분포 (entry / exit 둘 다)
  const hourlyData = useMemo(() => {
    const map = new Map<number, { hour: string; entry: number; exit: number }>();
    for (let h = 0; h < 24; h++) {
      map.set(h, { hour: `${h}시`, entry: 0, exit: 0 });
    }
    for (const r of records) {
      if (r.entry_time) {
        const h = new Date(r.entry_time).getHours();
        const b = map.get(h);
        if (b) b.entry += 1;
      }
      if (r.exit_time) {
        const h = new Date(r.exit_time).getHours();
        const b = map.get(h);
        if (b) b.exit += 1;
      }
    }
    return Array.from(map.values());
  }, [records]);

  // 피크 시간대 (entry 기준)
  const peakHour = useMemo(() => {
    let max = 0;
    let h = null as number | null;
    for (const b of hourlyData) {
      if (b.entry > max) {
        max = b.entry;
        h = parseInt(b.hour);
      }
    }
    return max > 0 ? { hour: h!, count: max } : null;
  }, [hourlyData]);

  // 슬롯별 사용 빈도
  const slotUsage = useMemo(() => {
    const map = new Map<string, number>();
    for (const r of records) {
      if (!r.slot_code) continue;
      map.set(r.slot_code, (map.get(r.slot_code) ?? 0) + 1);
    }
    return Array.from(map.entries())
      .map(([code, count]) => ({ code, count }))
      .sort((a, b) => b.count - a.count);
  }, [records]);

  // 긴급 로그 사유별 분포
  const emergencyByReason = useMemo(() => {
    const map = new Map<EmergencyReason, number>();
    for (const log of emergencyData?.items ?? []) {
      map.set(log.reason, (map.get(log.reason) ?? 0) + 1);
    }
    return Array.from(map.entries())
      .map(([reason, count]) => ({
        reason,
        label: REASON_LABEL[reason] ?? reason,
        count,
      }))
      .sort((a, b) => b.count - a.count);
  }, [emergencyData?.items]);

  const totalEmergency = emergencyData?.items.length ?? 0;
  const unresolvedEmergency = emergencyData?.items.filter((l) => !l.resolved_at).length ?? 0;

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">리포트</h2>
        <span className="text-sm text-slate-400">
          {records.length}건 집계{records.length === 100 ? ' (최대치)' : ''}
        </span>
      </header>

      {/* 기간 선택 */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl p-4 flex flex-wrap gap-3 items-end">
        <div className="flex gap-2">
          {PRESET_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setPreset(opt.value)}
              className={`px-3 py-2 rounded-lg text-sm border transition-colors ${
                preset === opt.value
                  ? 'bg-sky-500/10 border-sky-500/40 text-sky-300'
                  : 'bg-slate-700 border-slate-600 text-slate-300 hover:bg-slate-600'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
        {preset === 'custom' && (
          <>
            <div className="flex flex-col gap-1">
              <label className="text-xs text-slate-400">시작일</label>
              <input
                type="date"
                value={customFrom}
                onChange={(e) => setCustomFrom(e.target.value)}
                className="h-10 bg-slate-700 border border-slate-600 rounded-lg px-3 text-sm text-white focus:outline-none focus:border-sky-500"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-xs text-slate-400">종료일</label>
              <input
                type="date"
                value={customTo}
                onChange={(e) => setCustomTo(e.target.value)}
                className="h-10 bg-slate-700 border border-slate-600 rounded-lg px-3 text-sm text-white focus:outline-none focus:border-sky-500"
              />
            </div>
          </>
        )}
      </div>

      {/* KPI 4 카드 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          label="총 입차"
          value={entryCount}
          suffix="건"
          loading={isLoading && !recordsData}
        />
        <KpiCard
          label="총 출차"
          value={exitCount}
          suffix="건"
          loading={isLoading && !recordsData}
        />
        <KpiCard
          label="평균 주차 시간"
          value={avgParkingMinutes ?? '—'}
          suffix={avgParkingMinutes != null ? '분' : ''}
          loading={isLoading && !recordsData}
        />
        <KpiCard
          label="피크 시간대"
          value={peakHour ? `${peakHour.hour}시` : '—'}
          suffix={peakHour ? `${peakHour.count}건` : ''}
          loading={isLoading && !recordsData}
        />
      </div>

      {/* 시간대별 차트 (전체 24h 분포) */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
        <h3 className="text-base font-semibold text-white mb-4">시간대별 입출차 분포</h3>
        <div className="h-56 -ml-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={hourlyData} margin={{ top: 5, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
              <XAxis
                dataKey="hour"
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                axisLine={{ stroke: '#475569' }}
                tickLine={false}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                axisLine={{ stroke: '#475569' }}
                tickLine={false}
                width={28}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#1e293b',
                  border: '1px solid #475569',
                  borderRadius: '0.5rem',
                  fontSize: '12px',
                }}
                cursor={{ fill: 'rgba(148, 163, 184, 0.08)' }}
              />
              <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }} iconType="circle" />
              <Bar dataKey="entry" name="입차" fill="#38bdf8" radius={[3, 3, 0, 0]} />
              <Bar dataKey="exit" name="출차" fill="#fb7185" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 슬롯 빈도 (맵 heatmap) + 긴급 분포 (2-col) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SlotUsageHeatmap usage={slotUsage} />

        <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
          <div className="flex items-baseline justify-between mb-4">
            <h3 className="text-base font-semibold text-white">긴급 로그</h3>
            <span className="text-xs text-slate-500">
              전체 {totalEmergency}건{' '}
              {unresolvedEmergency > 0 && (
                <span className="text-rose-400">· 미해결 {unresolvedEmergency}</span>
              )}
            </span>
          </div>
          {emergencyByReason.length === 0 ? (
            <p className="text-sm text-slate-500">긴급 로그가 없습니다.</p>
          ) : (
            <ul className="space-y-2">
              {emergencyByReason.map((e) => (
                <li
                  key={e.reason}
                  className="flex items-center justify-between text-sm"
                >
                  <span className="text-slate-300">{e.label}</span>
                  <span className="text-slate-200 tabular-nums font-semibold">
                    {e.count}건
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

interface KpiCardProps {
  label: string;
  value: number | string;
  suffix?: string;
  loading?: boolean;
}

function KpiCard({ label, value, suffix, loading }: KpiCardProps) {
  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <p className="text-xs text-slate-400 mb-2">{label}</p>
      {loading ? (
        <p className="text-slate-500 text-sm">…</p>
      ) : (
        <p className="text-3xl font-bold text-white tabular-nums">
          {value}
          {suffix && <span className="text-base text-slate-400 ml-1">{suffix}</span>}
        </p>
      )}
    </div>
  );
}

// ─── 슬롯별 사용 빈도 — ParkingMap 위에 단일 색(sky) 투명도 heatmap 으로 표시 ──
interface SlotUsageHeatmapProps {
  usage: { code: string; count: number }[];
}

function SlotUsageHeatmap({ usage }: SlotUsageHeatmapProps) {
  const slotsQuery = useSlots();

  // 코드 → count 매핑
  const usageByCode = useMemo(() => {
    const m = new Map<string, number>();
    for (const u of usage) m.set(u.code, u.count);
    return m;
  }, [usage]);

  const maxCount = useMemo(
    () => usage.reduce((mx, u) => Math.max(mx, u.count), 0),
    [usage],
  );

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <div className="flex items-baseline justify-between mb-4">
        <h3 className="text-base font-semibold text-white">슬롯별 사용 빈도</h3>
        <span className="text-xs text-slate-500">
          {usage.length === 0 ? '데이터 없음' : `최대 ${maxCount}회`}
        </span>
      </div>

      {!slotsQuery.data ? (
        <p className="text-sm text-slate-500">불러오는 중…</p>
      ) : (
        <div className="bg-slate-900/60 rounded-lg overflow-hidden aspect-[16/10]">
          <ParkingMap
            apriltags={FULLMAP_MOCK_APRILTAGS}
            slots={slotsQuery.data.items}
            className="w-full h-full"
          >
            {() => (
              <>
                {slotsQuery.data.items.map((slot) => {
                  if (slot.apriltag_id == null) return null;
                  const tag = FULLMAP_MOCK_APRILTAGS.find((a) => a.id === slot.apriltag_id);
                  if (!tag) return null;
                  const count = usageByCode.get(slot.slot_code) ?? 0;
                  // opacity 범위: 0건 → 0 (덧칠 없음), 최대치 → 0.85.
                  const opacity = maxCount > 0 ? (count / maxCount) * 0.85 : 0;
                  if (opacity === 0) return null;
                  return (
                    <rect
                      key={`heat-${slot.slot_id}`}
                      x={tag.pos_x - 0.25}
                      y={-tag.pos_y - 0.425}
                      width={0.5}
                      height={0.85}
                      fill="#38bdf8"
                      opacity={opacity}
                      pointerEvents="none"
                    />
                  );
                })}
              </>
            )}
          </ParkingMap>
        </div>
      )}

      {/* 범례 — 색 강도 의미. 데이터 없을 땐 숨김. */}
      {maxCount > 0 && (
        <div className="mt-3 flex items-center gap-2 text-xs text-slate-400">
          <span>0회</span>
          <div className="flex-1 h-2 rounded-full bg-gradient-to-r from-sky-400/0 to-sky-400/85" />
          <span>{maxCount}회</span>
        </div>
      )}
    </div>
  );
}

