// 어드민 슬롯 맵 페이지.
//
// ParkingMap (257 에서 만든 공유 컴포넌트) 위에 슬롯을 클릭 가능하게 오버레이.
// 슬롯 클릭 시 우측 사이드 패널에 상세 정보 (GET /slots/{id}) 표시.
import { useMemo, useState } from 'react';

import { useApriltags } from '@/api/apriltag';
import { useRobots } from '@/api/robot';
import { useSlotDetail, useSlots } from '@/api/slot';
import ParkingMap from '@/components/map/ParkingMap';
import { isMockSlotId } from '@/constants/fullmapMock';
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
  // 로봇 팝오버 — 마커 클릭 시 활성화, 배경/X 클릭 시 해제.
  const [selectedRobotId, setSelectedRobotId] = useState<number | null>(null);
  const slotDetailQuery = useSlotDetail(selectedSlotId);

  // 추적할 로봇 목록 — BE 가 응답하면 그 결과, 아니면 폴백.
  const robots = robotsQuery.data?.items ?? FALLBACK_ROBOTS;

  // 페어 그룹핑.
  // robot.pair_robot_id 는 자기참조 FK 로 partner robot 의 id 를 가리킨다 (UNIQUE).
  // 즉 A.pair_robot_id = B.id 이면 두 로봇이 한 쌍.
  // 한쪽만 채워져 있어도 양쪽 모두 매칭되도록 byId 맵으로 파트너를 조회한다.
  const pairs = useMemo(() => {
    const byId = new Map<number, RobotListItem>();
    for (const r of robots) byId.set(r.robot_id, r);

    const result: { key: string; group: RobotListItem[] }[] = [];
    const seen = new Set<number>();

    for (const r of robots) {
      if (seen.has(r.robot_id)) continue;
      seen.add(r.robot_id);

      const partner =
        r.pair_robot_id != null ? byId.get(r.pair_robot_id) : undefined;
      if (partner && !seen.has(partner.robot_id)) {
        seen.add(partner.robot_id);
        const sorted = [r, partner].sort((a, b) => a.robot_id - b.robot_id);
        result.push({
          key: `pair-${sorted[0].robot_id}-${sorted[1].robot_id}`,
          group: sorted,
        });
      } else {
        result.push({ key: `solo-${r.robot_id}`, group: [r] });
      }
    }
    return result;
  }, [robots]);

  const isLoading = apriltagsQuery.isLoading || slotsQuery.isLoading;

  return (
    // 한 화면에 맞추기: main(overflow-auto)의 가용 높이를 다 채워 페이지 자체에 스크롤이 생기지 않게.
    <div className="h-full flex flex-col gap-6 min-h-0">
      <header className="flex items-baseline justify-between shrink-0">
        <h2 className="text-2xl font-bold text-white">슬롯 맵</h2>
        {slotsQuery.data && (
          <span className="text-sm text-zinc-400">
            전체 {slotsQuery.data.total_slots} · 사용 가능 {slotsQuery.data.total_available}
          </span>
        )}
      </header>

      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-4">
        {/* 맵 영역 — 부모 셀의 높이를 그대로 받아 SVG 가 가로/세로 중 작은 쪽에 맞춰 들어간다.
            팝오버가 열려 있을 때 빈 공간 클릭으로 닫히도록 컨테이너에 onClick 부착.
            슬롯/로봇 마커는 자체적으로 stopPropagation 한다. */}
        <div
          className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 min-h-0 overflow-hidden"
          onClick={() => setSelectedRobotId(null)}
        >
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
              {(bounds) => (
                <>
                  {/* 클릭 영역 — apriltag 위에 투명 사각형. ParkingMap 의 슬롯 위에 겹쳐 클릭 받음.
                      목 슬롯(slot_id<0) 은 백엔드 detail fetch 불가라 클릭 비활성화. */}
                  {slotsQuery.data!.items.map((slot) => {
                    if (isMockSlotId(slot.slot_id)) return null;
                    const tag = apriltagsQuery.data!.items.find(
                      (a) => a.id === slot.apriltag_id,
                    );
                    if (!tag) return null;
                    return (
                      <rect
                        key={`click-${slot.slot_id}`}
                        x={tag.pos_x - 0.25}
                        y={-tag.pos_y - 0.425}
                        width={0.5}
                        height={0.85}
                        fill="transparent"
                        className="cursor-pointer"
                        onClick={(e) => {
                          // 슬롯 클릭은 로봇 팝오버 닫기 핸들러로 버블링되지 않게 한다.
                          e.stopPropagation();
                          setSelectedSlotId(slot.slot_id);
                        }}
                      />
                    );
                  })}

                  {/* 페어별 오버레이(경로 + 마커 + 팝오버).
                      선택된 로봇이 포함된 페어를 맨 뒤에 렌더 → SVG 페인팅 순서상 다른
                      페어의 마커보다 위에 그려져 팝오버가 가려지지 않는다. */}
                  {[...pairs]
                    .sort((a, b) => {
                      const aHas = a.group.some((r) => r.robot_id === selectedRobotId);
                      const bHas = b.group.some((r) => r.robot_id === selectedRobotId);
                      return (aHas ? 1 : 0) - (bHas ? 1 : 0);
                    })
                    .map((p) => (
                      <PairLayer
                        key={p.key}
                        robots={p.group}
                        bounds={bounds}
                        selectedRobotId={selectedRobotId}
                        onSelectRobot={setSelectedRobotId}
                        onClosePopover={() => setSelectedRobotId(null)}
                      />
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

        {/* 상세 패널 — 내용이 길어도 자체 스크롤로 처리, 페이지에 스크롤 안 생기게 */}
        <aside className="bg-zinc-900 border border-zinc-800 rounded-xl p-5 min-h-0 overflow-auto">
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
