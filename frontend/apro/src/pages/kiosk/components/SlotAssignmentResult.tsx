import { cn } from '../../../lib/utils';

interface SlotAssignmentResultProps {
  licensePlate: string;
  slotCode: string;           // 예: A-12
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
    <div className="flex flex-col items-center justify-center min-h-[80vh] gap-12 text-center">
      <div>
        <div className="inline-flex items-center justify-center w-24 h-24 bg-green-500 text-white rounded-full text-5xl mb-6">
          ✓
        </div>
        <h1 className="text-5xl font-bold mb-2 text-green-400">슬롯 배정 완료</h1>
        <p className="text-2xl text-zinc-300">차량 번호 {licensePlate}</p>
      </div>

      {/* 배정된 슬롯 크게 표시 */}
      <div className="card w-full max-w-md py-12">
        <p className="text-zinc-400 text-xl mb-3">배정된 주차 위치</p>
        <div className="text-[6rem] font-bold font-mono tracking-widest text-primary-500">
          {slotCode}
        </div>
      </div>

      <div className="flex flex-col gap-4 w-full max-w-md">
        <button
          onClick={onConfirm}
          className="kiosk-button bg-green-600 hover:bg-green-700 text-white text-3xl"
        >
          확인하고 이동하기
        </button>

        {onCancel && (
          <button
            onClick={onCancel}
            className="kiosk-button bg-zinc-700 hover:bg-zinc-600 text-white text-3xl"
          >
            취소
          </button>
        )}
      </div>

      <p className="text-zinc-500 text-sm">
        로봇이 차량을 {slotCode} 위치로 이동시킵니다
      </p>
    </div>
  );
}