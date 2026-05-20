import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useParkingExit } from '@/api/parking';
import { toUserFriendlyMessage } from '@/lib/api';
import type { ParkingExitResponse } from '@/types/api';

import KioskMapPreview from './components/KioskMapPreview';
import LicensePlateInput from './components/LicensePlateInput';
import ResultCard from './components/ResultCard';

type View =
  | { type: 'form'; error: string | null }
  | { type: 'success'; data: ParkingExitResponse };

export default function KioskExit() {
  const navigate = useNavigate();
  const exitMutation = useParkingExit();
  const [view, setView] = useState<View>({ type: 'form', error: null });

  const handleSubmit = (license_plate: string) => {
    exitMutation.mutate(
      { license_plate },
      {
        onSuccess: (data) => setView({ type: 'success', data }),
        onError: (err: unknown) => setView({ type: 'form', error: toUserFriendlyMessage(err) }),
      },
    );
  };

  if (view.type === 'success') {
    const { record_id, license_plate, message } = view.data;
    return (
      <ResultCard
        variant="success"
        title="출차 접수 완료"
        description={message}
        primaryLabel="홈으로"
        onPrimary={() => navigate('/')}
      >
        <div className="grid grid-cols-2 gap-4 items-stretch">
          <div className="bg-slate-100 rounded-xl p-6 flex flex-col justify-center">
            <p className="text-sm text-slate-500 mb-1">차량번호</p>
            <p className="text-2xl font-bold text-slate-900">{license_plate}</p>
          </div>
          <KioskMapPreview recordId={record_id} destination="exit" slotId={null} />
        </div>
      </ResultCard>
    );
  }

  return (
    <LicensePlateInput
      title="출차"
      submitLabel="출차 요청"
      onSubmit={handleSubmit}
      onCancel={() => navigate('/')}
      isSubmitting={exitMutation.isPending}
      errorMessage={view.error}
    />
  );
}
