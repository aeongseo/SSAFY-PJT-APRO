// 입차 대기 차량 — 입차 zone 좌표에 스폰.
//
// "대기" 정의: parking_status 가 'unassigned' 또는 'assigned' 인 record
//   = 입차 요청은 들어왔으나 아직 슬롯에 도착(parked) 하지 않은 차량.
//   (이 상태에 있다는 것 자체가 /parking/entry 가 이미 호출돼 entry_time 이 set 됐음을 의미.
//   BE RecordListItem 은 entry_time 을 노출하지 않으므로 별도 필터는 불가/불필요.)
//   lift 이후 ~ lower 전까진 BE 상태가 'assigned' 일 수 있어 화면상 페어 운반 차량과 겹칠 수
//   있지만, PairLayer 의 CarBetweenRobots 가 마커 위로 올라오면서 시각적 우선순위가 잡힌다.
//
// 여러 대 대기 시: 입차 zone 좌표를 기준으로 살짝씩 offset 하여 stack.
import { useMemo } from 'react';

import { useRecords } from '@/api/record';
import type { AprilTagItem } from '@/types/api';

const CAR_BODY_COLORS = [
  'fill-slate-300',
  'fill-slate-100',
  'fill-slate-700',
  'fill-rose-700',
  'fill-sky-700',
];

interface Props {
  apriltags: AprilTagItem[];
}

export default function EntryZoneCars({ apriltags }: Props) {
  // [SM-308] entry zone 차량 표시 비활성화 — 시연 중 시뮬 환경의 entry car 와 겹쳐 보임.
  // 필요 시 아래 early return 만 제거하면 복구.
  void apriltags;
  return null;
  // eslint-disable-next-line no-unreachable
  const entryTag = apriltags.find((a) => a.zone === 'entry');

  // 최근 record 100개 — 그 안에 'unassigned'/'assigned' 만 필터.
  // refetchInterval 은 useRecords 가 별도 설정 안 해서 useQuery 기본(없음) — 다른 query
  // (parking-status WS) 가 invalidate 해주므로 OK. 직접 폴링 필요 시 record.ts 수정.
  const { data } = useRecords({ size: 100 });

  const waiting = useMemo(() => {
    if (!data) return [];
    return data.items.filter(
      (r) => r.parking_status === 'unassigned' || r.parking_status === 'assigned',
    );
  }, [data]);

  if (!entryTag || waiting.length === 0) return null;

  // 입차 zone 중앙 좌표 (SVG y 반전).
  const baseX = entryTag.pos_x;
  const baseY = -entryTag.pos_y;

  return (
    <g pointerEvents="none">
      {waiting.map((r, idx) => {
        // 살짝씩 위로 offset (큐 시각화). 최대 3개 노출 + 나머지는 +N 뱃지.
        if (idx >= 3) return null;
        const ox = idx * 0.04;
        const oy = -idx * 0.06;
        const color = CAR_BODY_COLORS[Math.abs(r.record_id) % CAR_BODY_COLORS.length];
        return (
          <g
            key={r.record_id}
            transform={`translate(${baseX + ox} ${baseY + oy}) rotate(90)`}
            style={{ opacity: 0.92 }}
          >
            {/* 차 본체 (작게 — 입차 zone 사이즈에 맞춤) */}
            <rect x={-0.15} y={-0.27} width={0.3} height={0.54} rx={0.08} className={color} />
            {/* 앞유리 */}
            <rect x={-0.11} y={-0.20} width={0.22} height={0.12} rx={0.03} className="fill-slate-900/70" />
            {/* 뒷유리 */}
            <rect x={-0.10} y={0.07} width={0.20} height={0.09} rx={0.025} className="fill-slate-900/60" />
            {/* 휠 */}
            <rect x={-0.17} y={-0.18} width={0.03} height={0.08} rx={0.01} className="fill-slate-900" />
            <rect x={0.14} y={-0.18} width={0.03} height={0.08} rx={0.01} className="fill-slate-900" />
            <rect x={-0.17} y={0.10} width={0.03} height={0.08} rx={0.01} className="fill-slate-900" />
            <rect x={0.14} y={0.10} width={0.03} height={0.08} rx={0.01} className="fill-slate-900" />
          </g>
        );
      })}
      {/* +N 뱃지 — 3대 초과 대기 차량 카운트 */}
      {waiting.length > 3 && (
        <g transform={`translate(${baseX + 0.25} ${baseY - 0.3})`}>
          <circle r={0.08} className="fill-rose-500 stroke-white" strokeWidth={0.01} />
          <text
            x={0}
            y={0.03}
            textAnchor="middle"
            className="fill-white font-bold pointer-events-none"
            style={{ fontSize: 0.09 }}
          >
            +{waiting.length - 3}
          </text>
        </g>
      )}
    </g>
  );
}
