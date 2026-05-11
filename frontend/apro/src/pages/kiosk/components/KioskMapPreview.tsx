// 키오스크 결과 화면용 맵 미리보기.
//
// recordId 와 destination 을 받아 BE 경로 fetch + 폴백 후
// ParkingMap 위에 PathPolyline + CarMarker 애니메이션을 표시한다.
import { useApriltags } from '@/api/apriltag';
import { useSlots } from '@/api/slot';
import CarMarker from '@/components/map/CarMarker';
import ParkingMap from '@/components/map/ParkingMap';
import PathPolyline from '@/components/map/PathPolyline';
import { usePathForRecord } from '@/hooks/usePathForRecord';

interface Props {
  recordId: number;
  destination: 'slot' | 'exit';
  /** 배정 슬롯 id — 강조 표시용 */
  slotId: number | null;
}

export default function KioskMapPreview({ recordId, destination, slotId }: Props) {
  const apriltagsQuery = useApriltags();
  const slotsQuery = useSlots();
  const { path, isLoading } = usePathForRecord(recordId, destination);

  if (isLoading || !apriltagsQuery.data || !slotsQuery.data) {
    return (
      <div className="w-full aspect-square bg-zinc-800 rounded-xl flex items-center justify-center">
        <p className="text-zinc-400">맵 불러오는 중…</p>
      </div>
    );
  }

  return (
    <div className="w-full aspect-square bg-zinc-800 rounded-xl overflow-hidden">
      <ParkingMap
        apriltags={apriltagsQuery.data.items}
        slots={slotsQuery.data.items}
        highlightedSlotId={slotId}
        className="w-full h-full"
      >
        {() => (
          <>
            {path && <PathPolyline path={path} />}
            {path && <CarMarker path={path} durationMs={8000} />}
          </>
        )}
      </ParkingMap>
    </div>
  );
}
