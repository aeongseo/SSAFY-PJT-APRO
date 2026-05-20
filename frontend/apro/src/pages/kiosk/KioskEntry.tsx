import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useParkingEntry } from '@/api/parking';
import { toUserFriendlyMessage } from '@/lib/api';
import type { ParkingEntryResponse } from '@/types/api';

import KioskMapPreview from './components/KioskMapPreview';
import LicensePlateInput from './components/LicensePlateInput';
import ResultCard from './components/ResultCard';

type View =
  | { type: 'form'; error: string | null }
  | { type: 'success'; data: ParkingEntryResponse };

export default function KioskEntry() {
  const navigate = useNavigate();
  const entryMutation = useParkingEntry();
  const [view, setView] = useState<View>({ type: 'form', error: null });

  const handleSubmit = (license_plate: string) => {
    entryMutation.mutate(
      { license_plate },
      {
        onSuccess: (data) => {
          if (data.entry_status === 'rejected') {
            setView({ type: 'form', error: '현재 주차 가능한 슬롯이 없습니다.' });
            return;
          }
          setView({ type: 'success', data });
        },
        onError: (err) => {
          setView({ type: 'form', error: toUserFriendlyMessage(err) });
        },
      },
    );
  };

  if (view.type === 'success') {
    const { id, license_plate, slot_code, slot_id } = view.data;
    return (
      <ResultCard
        variant="success"
        title="입차 접수 완료"
        description={`로봇이 차량을 ${slot_code} 슬롯으로 이동시킵니다.`}
        primaryLabel="홈으로"
        onPrimary={() => navigate('/')}
      >
        <div className="grid grid-cols-2 gap-4 items-stretch">
          <div className="bg-slate-100 rounded-xl p-6 flex flex-col justify-center">
            <p className="text-sm text-slate-500 mb-1">차량번호</p>
            <p className="text-2xl font-bold mb-4 text-slate-900">{license_plate}</p>
            <p className="text-sm text-slate-500 mb-1">배정 슬롯</p>
            <p className="text-2xl font-bold text-sky-600">{slot_code}</p>
          </div>
          <KioskMapPreview recordId={id} destination="slot" slotId={slot_id} />
        </div>
      </ResultCard>
    );
  }

  return (
    <LicensePlateInput
      title="입차"
      submitLabel="입차 요청"
      onSubmit={handleSubmit}
      onCancel={() => navigate('/')}
      isSubmitting={entryMutation.isPending}
      errorMessage={view.error}
    />
  );
}
