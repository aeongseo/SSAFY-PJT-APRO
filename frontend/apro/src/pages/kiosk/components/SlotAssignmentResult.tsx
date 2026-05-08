import { cn } from '../../../lib/utils';

interface SlotAssignmentResultProps {
  licensePlate: string;
  slotCode: string;
  onConfirm: () => void;
  onCancel?: () => void;
}

export default function SlotAssignmentResult({
  licensePlate,
  slotCode,
  onConfirm,
  onCancel,
}: SlotAssignmentResultProps) {
  return (
    <div className="min-h-screen bg-zinc-950 text-white flex flex-col items-center justify-center p-8">
      <div className="max-w-3xl w-full text-center">
        {/* 성공 메시지 */}
        <div className="mb-8">
          <div className="inline-flex items-center justify-center w-20 h-20 bg-green-500 text-white rounded-full text-5xl mb-4">
            ✓
          </div>
          <h1 className="text-4xl font-bold text-green-400">슬롯 배정 완료</h1>
          <p className="text-xl text-zinc-400 mt-2">
            차량 번호 <span className="text-white">{licensePlate}</span>
          </p>
        </div>

        {/* 중앙 맵 영역 - 나중에 실제 맵으로 교체 예정 */}
        <div className="mb-10">
          <p className="text-zinc-400 text-lg mb-3">배정된 주차 위치</p>
          
          {/* 맵 자리 (가운데 크게) */}
          <div className="aspect-video bg-zinc-900 border-2 border-zinc-700 rounded-3xl flex items-center justify-center text-zinc-500 text-xl font-medium">
            [ 주차장 맵 + 경로 표시 영역 ]
            <br />
            (A-12 위치에 차량 이동 경로)
          </div>

          {/* 슬롯 코드 보조 표시 */}
          <div className="mt-6 inline-block px-10 py-4 bg-zinc-800 rounded-2xl">
            <span className="text-zinc-400 text-lg">배정 슬롯</span>
            <span className="ml-4 text-5xl font-bold text-primary-400 font-mono">
              {slotCode}
            </span>
          </div>
        </div>

        {/* 버튼 영역 */}
        <div className="flex flex-col gap-4 w-full max-w-md mx-auto">
          <button
            onClick={onConfirm}
            className="kiosk-button bg-green-600 hover:bg-green-700 text-white text-3xl py-7"
          >
            확인하고 이동하기
          </button>

          {onCancel && (
            <button
              onClick={onCancel}
              className="kiosk-button bg-zinc-700 hover:bg-zinc-600 text-white text-3xl py-7"
            >
              취소
            </button>
          )}
        </div>
      </div>
    </div>
  );
}