import { useState } from 'react';
import { cn } from '../../../lib/utils';

export default function VehicleNumberInput() {
  const [plateNumber, setPlateNumber] = useState('');

  const handleInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    let value = e.target.value.toUpperCase();
    // 한국 차량 번호 형식 간단 필터링 (숫자 + 한글 + 숫자)
    value = value.replace(/[^0-9가-힣]/g, '');
    if (value.length > 8) value = value.slice(0, 8);
    setPlateNumber(value);
  };

  const handleSubmit = () => {
    if (plateNumber.length >= 7) {
      alert(`차량 번호 "${plateNumber}" 입력 완료! (API 연동 예정)`);
      // 나중에 API 호출 + 슬롯 배정 화면으로 이동
    } else {
      alert('차량 번호를 정확히 입력해주세요.');
    }
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-[80vh] gap-10">
      <div className="text-center">
        <h1 className="text-5xl font-bold mb-2">차량 번호를 입력해주세요</h1>
        <p className="text-xl text-zinc-400">번호판을 정확히 입력하면 자동으로 자리를 찾아드려요</p>
      </div>

      <div className="w-full max-w-md">
        <input
          type="text"
          value={plateNumber}
          onChange={handleInput}
          placeholder="12가 3456"
          className={cn(
            "w-full text-center text-6xl font-mono tracking-widest py-8 rounded-3xl",
            "bg-white text-black border-4 border-primary-500 focus:outline-none",
            "placeholder:text-zinc-300"
          )}
          maxLength={8}
        />
      </div>

      <button
        onClick={handleSubmit}
        className="kiosk-button bg-primary-600 hover:bg-primary-700 text-white w-full max-w-md"
      >
        확인
      </button>

      <div className="text-sm text-zinc-500 text-center">
        예시: 123가4567 또는 12가3456
      </div>
    </div>
  );
}