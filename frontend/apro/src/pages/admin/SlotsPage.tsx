// 어드민 슬롯 페이지 — 카카오맵 스타일 플로팅 카드.
//
// 맵 자체는 AdminMapBackground 가 셸 레벨에서 그리므로 이 페이지는 더 이상 ParkingMap 을
// 직접 렌더하지 않는다. 다음 두 가지 플로팅 카드만 띄운다.
//   - 좌상단: 슬롯 통계 (전체/사용 가능)
//   - 우측: 슬롯 상세 (배경 맵에서 슬롯 클릭 시 표시)
//
// 컨테이너는 pointer-events-none 으로 두고 카드만 pointer-events-auto 로 잡아,
// 빈 영역 클릭이 배경 맵까지 통과하도록 한다 (AdminLayout 의 mainPassThrough 와 짝).
import { X } from 'lucide-react';
import { useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';

import { useSlotDetail } from '@/api/slot';
import type { SlotStatus } from '@/types/api';

import { useMapContext } from './MapContext';

const STATUS_LABEL: Record<SlotStatus, { label: string; color: string }> = {
  available: { label: '사용 가능', color: 'text-emerald-400' },
  reserved: { label: '예약됨', color: 'text-amber-400' },
  occupied: { label: '주차중', color: 'text-slate-300' },
};

export default function SlotsPage() {
  const { selectedSlotId, setSelectedSlotId, setSelectedRobotId } = useMapContext();
  const slotDetailQuery = useSlotDetail(selectedSlotId);

  // Robot Detail 페이지의 미니맵 카드에서 ?robot=<id> 로 진입할 때 자동 팝오버 표시.
  // 1회 처리 후 쿼리스트링을 비워 다음 진입 시에는 일반 슬롯 화면으로 시작한다.
  const [searchParams, setSearchParams] = useSearchParams();
  useEffect(() => {
    const robotParam = searchParams.get('robot');
    if (!robotParam) return;
    const id = Number(robotParam);
    if (Number.isNaN(id)) return;
    setSelectedRobotId(id);
    setSearchParams({}, { replace: true });
  }, [searchParams, setSearchParams, setSelectedRobotId]);

  return (
    <div className="relative h-full w-full pointer-events-none overflow-hidden">
      {/* 통계(전체/사용 가능) 는 Header 우측으로 옮겨졌다 — 맵 위에 띄우지 않는다. */}

      {/* 우측 슬라이드인 드로어 — 슬롯 선택 시 풀높이로 밀려나옴.
          AdminMapBackground 가 동시에 right 를 줄여 맵이 가려지지 않게 한다.
          항상 마운트되며 selectedSlotId 가 없을 때는 translate-x-full 로 화면 밖에 숨음. */}
      <aside
        className={`absolute top-0 right-0 bottom-0 w-80 pointer-events-auto bg-slate-800/95 backdrop-blur-md border border-slate-700 rounded-2xl shadow-2xl flex flex-col transition-transform duration-300 ease-out ${
          selectedSlotId != null ? 'translate-x-0' : 'translate-x-[calc(100%+1rem)]'
        }`}
      >
        <div className="flex items-start justify-between p-5 pb-3 shrink-0">
          <h3 className="text-sm font-semibold text-slate-400">슬롯 상세</h3>
          <button
            type="button"
            onClick={() => setSelectedSlotId(null)}
            className="text-slate-400 hover:text-white -m-1 p-1"
            aria-label="닫기"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-auto px-5 pb-5">
          {slotDetailQuery.isLoading ? (
            <p className="text-sm text-slate-500">불러오는 중…</p>
          ) : slotDetailQuery.error ? (
            <p className="text-sm text-rose-400">불러올 수 없습니다.</p>
          ) : slotDetailQuery.data ? (
            <SlotDetailPanel data={slotDetailQuery.data} />
          ) : null}
        </div>
      </aside>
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
        <p className="text-xs text-slate-500 mb-1">슬롯 코드</p>
        <p className="text-2xl font-bold text-white">{data.slot_code}</p>
      </div>

      <div>
        <p className="text-xs text-slate-500 mb-1">상태</p>
        <p className={`text-sm font-semibold ${status.color}`}>{status.label}</p>
      </div>

      {data.record ? (
        <div className="bg-slate-700/50 rounded-lg p-4 space-y-3">
          <div>
            <p className="text-xs text-slate-500 mb-1">차량번호</p>
            <p className="text-lg font-bold text-white">{data.record.license_plate}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500 mb-1">입차 시각</p>
            <p className="text-sm text-slate-300">
              {data.record.entry_time
                ? new Date(data.record.entry_time).toLocaleString('ko-KR')
                : '—'}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500 mb-1">주차 시간</p>
            <p className="text-sm text-slate-300 tabular-nums">
              {data.record.duration_minutes}분
            </p>
          </div>
        </div>
      ) : (
        <p className="text-sm text-slate-500">현재 비어있습니다.</p>
      )}
    </div>
  );
}
