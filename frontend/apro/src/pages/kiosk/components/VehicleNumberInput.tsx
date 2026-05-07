import { useState } from 'react';
import { cn } from '../../../lib/utils';

interface VehicleNumberInputProps {
  onSubmit: (plateNumber: string) => void;
}

export default function VehicleNumberInput({ onSubmit }: VehicleNumberInputProps) {
  const [plateNumber, setPlateNumber] = useState('');
  const [isComposing, setIsComposing] = useState(false);

  const handleCompositionStart = () => setIsComposing(true);

  const handleCompositionEnd = (e: React.CompositionEvent<HTMLInputElement>) => {
    setIsComposing(false);
    let value = e.currentTarget.value.toUpperCase();
    value = value.replace(/[^0-9가-힣]/g, '');
    if (value.length > 9) value = value.slice(0, 9);
    setPlateNumber(value);
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (isComposing) {
      setPlateNumber(e.target.value.toUpperCase());
      return;
    }
    let value = e.target.value.toUpperCase();
    value = value.replace(/[^0-9가-힣]/g, '');
    if (value.length > 9) value = value.slice(0, 9);
    setPlateNumber(value);
  };

  const handleSubmit = () => {
    if (plateNumber.length >= 7) {
      onSubmit(plateNumber);
    } else {
      alert('차량 번호를 7자리 이상 입력해주세요.');
    }
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-[80vh] gap-10">
      <div className="text-center">
        <h1 className="text-5xl font-bold mb-3">차량 번호를 입력해주세요</h1>
        <p className="text-2xl text-zinc-400">예: 12가3456 또는 123가4567</p>
      </div>

      <div className="w-full max-w-md">
        <input
          type="text"
          value={plateNumber}
          onChange={handleChange}
          onCompositionStart={handleCompositionStart}
          onCompositionEnd={handleCompositionEnd}
          placeholder="12가3456"
          maxLength={9}
          className={cn(
            "w-full text-center text-6xl font-mono tracking-widest py-10 rounded-3xl",
            "bg-white text-black border-4 border-primary-500 focus:outline-none focus:border-primary-600",
            "placeholder:text-zinc-300"
          )}
        />
      </div>

      <button
        onClick={handleSubmit}
        disabled={plateNumber.length < 7}
        className="kiosk-button bg-primary-600 hover:bg-primary-700 disabled:bg-zinc-600 w-full max-w-md"
      >
        확인
      </button>
    </div>
  );
}