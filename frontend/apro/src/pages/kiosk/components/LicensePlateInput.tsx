import { useState, type FormEvent } from 'react';

import Button from '@/components/ui/Button';

interface Props {
  title: string;
  submitLabel: string;
  /** 부모로 전달되는 차량번호. 호출부가 mutation 등을 실행한다. */
  onSubmit: (licensePlate: string) => void;
  onCancel: () => void;
  /** 진행 중 비활성 표시 */
  isSubmitting?: boolean;
  /** 서버 에러 메시지 표시용 */
  errorMessage?: string | null;
}

export default function LicensePlateInput({
  title,
  submitLabel,
  onSubmit,
  onCancel,
  isSubmitting,
  errorMessage,
}: Props) {
  const [value, setValue] = useState('');

  // 키오스크 특성상 차량번호 형식이 다양해 클라이언트 검증은 최소화한다.
  // (구형/신형/지역명 포함/임시번호 등) 형식 검증은 서버가 최종 권한.
  const trimmed = value.trim();
  const canSubmit = trimmed.length > 0 && !isSubmitting;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    onSubmit(trimmed);
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-white flex items-center justify-center p-6">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-2xl bg-zinc-900 rounded-2xl p-10 shadow-2xl"
      >
        <h2 className="text-3xl font-bold mb-2">{title}</h2>
        <p className="text-zinc-400 mb-8">차량번호를 입력해주세요 (예: 12가3456)</p>

        <input
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          autoFocus
          inputMode="text"
          placeholder="12가3456"
          className="w-full h-20 px-6 text-3xl text-center tracking-widest rounded-xl bg-zinc-800 border border-zinc-700 focus:border-sky-500 focus:outline-none"
          disabled={isSubmitting}
        />

        <div className="min-h-6 mt-2">
          {errorMessage && <p className="text-rose-400 text-sm">{errorMessage}</p>}
        </div>

        <div className="grid grid-cols-2 gap-4 mt-8">
          <Button
            type="button"
            variant="ghost"
            size="lg"
            onClick={onCancel}
            disabled={isSubmitting}
          >
            취소
          </Button>
          <Button type="submit" variant="primary" size="lg" disabled={!canSubmit}>
            {isSubmitting ? '처리 중…' : submitLabel}
          </Button>
        </div>
      </form>
    </div>
  );
}
