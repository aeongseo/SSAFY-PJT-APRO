import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import VehicleNumberInput from './components/VehicleNumberInput';
import SlotAssignmentResult from './components/SlotAssignmentResult';

export default function KioskLayout() {
  const [plateNumber, setPlateNumber] = useState('');
  const [showResult, setShowResult] = useState(false);

  const handleSubmit = (number: string) => {
    setPlateNumber(number);
    setShowResult(true);
  };

  const handleCancel = () => {
    setShowResult(false);
    setPlateNumber('');
  };

  if (showResult) {
    return (
      <SlotAssignmentResult
        licensePlate={plateNumber}
        slotCode="A-12"
        onConfirm={() => alert('로봇이 차량을 이동시킵니다!')}
        onCancel={handleCancel}
      />
    );
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-white flex items-center justify-center p-6">
      <div className="w-full max-w-[1080px] mx-auto">
        <VehicleNumberInput onSubmit={handleSubmit} />
      </div>
    </div>
  );
}