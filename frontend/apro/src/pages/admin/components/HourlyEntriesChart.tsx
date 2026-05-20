// 시간대별 입출차 차트 — Overview 의 트렌드 카드.
//
// 오늘 0시 ~ 현재까지 records 를 받아 시간(hour) 별로 입차/출차 count 집계.
// recharts BarChart 로 표시.
//
// 데이터 소스: GET /parking/records?date_from=today (size=200 으로 넉넉히)
// — 새 BE 엔드포인트 없이 기존 데이터 클라이언트 집계.
import { useMemo } from 'react';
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

import { useRecords } from '@/api/record';

function todayStartIso(): string {
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  return now.toISOString();
}

interface HourBucket {
  hour: string; // "0시" ~ "23시"
  hourNum: number;
  entry: number;
  exit: number;
}

export default function HourlyEntriesChart() {
  // BE size 제약 최대 100. 하루 100건 넘는 환경이면 BE 집계 endpoint 가 필요하지만
  // 현재 시연 규모에선 충분. 한계 도달 시 별도 BE TODO.
  const todayIso = useMemo(() => todayStartIso(), []);
  const { data, isLoading, error } = useRecords({
    date_from: todayIso,
    size: 100,
  });

  const buckets = useMemo<HourBucket[]>(() => {
    const map = new Map<number, HourBucket>();
    for (let h = 0; h < 24; h++) {
      map.set(h, { hour: `${h}시`, hourNum: h, entry: 0, exit: 0 });
    }
    if (data?.items) {
      for (const r of data.items) {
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
    }
    return Array.from(map.values());
  }, [data]);

  // 현재 시각 이후 시간대는 차트에서 잘라낸다 (미래 0건이 부자연스러움).
  const currentHour = new Date().getHours();
  const visibleBuckets = buckets.slice(0, currentHour + 1);

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <header className="flex items-center justify-between mb-4">
        <h3 className="text-base font-semibold text-white">오늘 시간대별 입출차</h3>
        <span className="text-xs text-slate-500">현재 {currentHour}시까지</span>
      </header>

      {isLoading && !data ? (
        <p className="text-sm text-slate-500">불러오는 중…</p>
      ) : error ? (
        <p className="text-sm text-rose-400">집계 데이터를 가져오지 못했습니다.</p>
      ) : (
        <div className="h-56 -ml-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={visibleBuckets}
              margin={{ top: 5, right: 8, left: 0, bottom: 0 }}
            >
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
              <Legend
                wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }}
                iconType="circle"
              />
              <Bar dataKey="entry" name="입차" fill="#38bdf8" radius={[3, 3, 0, 0]} />
              <Bar dataKey="exit" name="출차" fill="#fb7185" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
