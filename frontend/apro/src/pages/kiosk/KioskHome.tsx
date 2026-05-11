import { useNavigate } from 'react-router-dom';

import Button from '@/components/ui/Button';

export default function KioskHome() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-zinc-950 text-white flex flex-col items-center justify-center p-8">
      <h1 className="text-5xl font-bold mb-4">apro 주차장</h1>
      <p className="text-zinc-400 mb-16 text-lg">진행할 작업을 선택해주세요</p>

      <div className="grid grid-cols-2 gap-8 w-full max-w-3xl">
        <Button
          size="xl"
          variant="primary"
          onClick={() => navigate('/kiosk/entry')}
          className="h-48 flex-col gap-3"
        >
          <span className="text-4xl">🅿️</span>
          <span>입차</span>
        </Button>
        <Button
          size="xl"
          variant="secondary"
          onClick={() => navigate('/kiosk/exit')}
          className="h-48 flex-col gap-3"
        >
          <span className="text-4xl">🚗</span>
          <span>출차</span>
        </Button>
      </div>
    </div>
  );
}
