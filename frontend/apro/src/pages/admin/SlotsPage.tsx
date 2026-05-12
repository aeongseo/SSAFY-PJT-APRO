// 어드민 슬롯 맵 페이지.
//
// ParkingMap (257 에서 만든 공유 컴포넌트) 위에 슬롯을 클릭 가능하게 오버레이.
// 슬롯 클릭 시 우측 사이드 패널에 상세 정보 (GET /slots/{id}) 표시.
import { useMemo, useState } from 'react';

import { useApriltags } from '@/api/apriltag';
import { useRobots } from '@/api/robot';
import { useSlotDetail, useSlots } from '@/api/slot';
import ParkingMap from '@/components/map/ParkingMap';
import { FALLBACK_ROBOTS } from '@/constants/robots';
import type { RobotListItem, SlotStatus } from '@/types/api';

import PairLayer from './components/PairLayer';

const STATUS_LABEL: Record<SlotStatus, { label: string; color: string }> = {
  available: { label: '사용 가능', color: 'text-emerald-400' },
  reserved: { label: '예약됨', color: 'text-amber-400' },
  occupied: { label: '주차중', color: 'text-zinc-300' },
};

export default function SlotsPage() {
  const apriltagsQuery = useApriltags();
  const slotsQuery = useSlots();
  const robotsQuery = useRobots();
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const slotDetailQuery = useSlotDetail(selectedSlotId);

  // 추적할 로봇 목록 — BE 가 응답하면 그 결과, 아니면 폴백.
  const robots = robotsQuery.data?.items ?? FALLBACK_ROBOTS;

  // pair_id 기준으로 그룹핑. 같은 pair_id 의 로봇들이 한 PairLayer 로 묶인다.
  // pair_id 가 누락된 경우(이론상 없지만 안전장치)에도 단독 페어로 처리.
  const pairs = useMemo(() => {
    const map = new Map<number | string, RobotListItem[]>();
    for (const r of robots) {
      const key = r.pair_id ?? `solo-${r.robot_id}`;
      const arr = map.get(key) ?? [];
      arr.push(r);
      map.set(key, arr);
    }
    return Array.from(map.entries());
  }, [robots]);

  const isLoading = apriltagsQuery.isLoading || slotsQuery.isLoading;

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">슬롯 맵</h2>
        {slotsQuery.data && (
          <span className="text-sm text-zinc-400">
            전체 {slotsQuery.data.total_slots} · 사용 가능 {slotsQuery.data.total_available}
          </span>
        )}
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-4">
        {/* 맵 영역 */}
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 aspect-square lg:aspect-auto lg:min-h-[600px]">
          {isLoading ? (
            <div className="h-full flex items-center justify-center text-zinc-500">
              맵 불러오는 중…
            </div>
          ) : apriltagsQuery.data && slotsQuery.data ? (
            <ParkingMap
              apriltags={apriltagsQuery.data.items}
              slots={slotsQuery.data.items}
              highlightedSlotId={selectedSlotId}
              className="w-full h-full"
            >
              {() => (
                <>
                  {/* 클릭 영역 — apriltag 위에 투명 사각형. ParkingMap 의 슬롯 위에 겹쳐 클릭 받음 */}
                  {slotsQuery.data!.items.map((slot) => {
                    const tag = apriltagsQuery.data!.items.find(
                      (a) => a.id === slot.apriltag_id,
                    );
                    if (!tag) return null;
                    return (
                      <rect
                        key={`click-${slot.slot_id}`}
                        x={tag.pos_x - 0.4}
                        y={tag.pos_y - 0.4}
                        width={0.8}
                        height={0.8}
                        fill="transparent"
                        className="cursor-pointer"
                        onClick={() => setSelectedSlotId(slot.slot_id)}
                      />
                    );
                  })}

                  {/* 페어별 오버레이(경로 + 마커 + 차량 박스) */}
                  {pairs.map(([key, pairRobots]) => (
                    <PairLayer key={key} robots={pairRobots} />
                  ))}
                </>
              )}
            </ParkingMap>
          ) : (
            <div className="h-full flex items-center justify-center text-rose-400">
              맵을 불러올 수 없습니다.
            </div>
          )}
        </div>

        {/* 상세 패널 */}
        <aside className="bg-zinc-900 border border-zinc-800 rounded-xl p-5">
          {selectedSlotId == null ? (
            <p className="text-sm text-zinc-500">
              슬롯을 클릭하면 상세 정보가 표시됩니다.
            </p>
          ) : slotDetailQuery.isLoading ? (
            <p className="text-sm text-zinc-500">불러오는 중…</p>
          ) : slotDetailQuery.error ? (
            <p className="text-sm text-rose-400">불러올 수 없습니다.</p>
          ) : slotDetailQuery.data ? (
            <SlotDetailPanel data={slotDetailQuery.data} />
          ) : null}
        </aside>
      </div>
    </div>
  );
}

function SlotDetailPanel({
  data,
}: {
  data: NonNullable<ReturnType<typeof useSlotDetail>['data']>;
}) {
  const status = STATUS_LABEL[data.status];
  return (
    <div className="space-y-4">
      <div>
        <p className="text-xs text-zinc-500 mb-1">슬롯 코드</p>
        <p className="text-2xl font-bold text-white">{data.slot_code}</p>
      </div>

      <div>
        <p className="text-xs text-zinc-500 mb-1">상태</p>
        <p className={`text-sm font-semibold ${status.color}`}>{status.label}</p>
      </div>

      {data.record ? (
        <div className="bg-zinc-800/50 rounded-lg p-4 space-y-3">
          <div>
            <p className="text-xs text-zinc-500 mb-1">차량번호</p>
            <p className="text-lg font-bold text-white">{data.record.license_plate}</p>
          </div>
          <div>
            <p className="text-xs text-zinc-500 mb-1">입차 시각</p>
            <p className="text-sm text-zinc-300">
              {data.record.entry_time
                ? new Date(data.record.entry_time).toLocaleString('ko-KR')
                : '—'}
            </p>
          </div>
          <div>
            <p className="text-xs text-zinc-500 mb-1">주차 시간</p>
            <p className="text-sm text-zinc-300 tabular-nums">
              {data.record.duration_minutes}분
            </p>
          </div>
        </div>
      ) : (
        <p className="text-sm text-zinc-500">현재 비어있습니다.</p>
      )}
    </div>
  );
}
