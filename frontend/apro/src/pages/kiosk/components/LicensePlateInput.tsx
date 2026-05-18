import { useState, type FormEvent } from 'react';

import Button from '@/components/ui/Button';

// 한국 자동차 번호판 권장 형식 (INFRA-294 클라이언트 hint).
//   12가3456            구형 (2~3자리 + 한글 + 4자리)
//   123가4567           신형
//   서울12가3456        지역명 포함
// 임시번호 / 영업용 / 외교차량 등 예외 케이스는 서버에서 최종 판정한다.
// 본 정규식은 제출을 차단하지 않고 hint 만 표시한다.
const PLATE_HINT_REGEX = /^(?:[가-힣]{2})?\d{2,3}[가-힣]\d{4}$/;

function isLikelyKoreanPlate(value: string): boolean {
  return PLATE_HINT_REGEX.test(value.replace(/\s+/g, ''));
}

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
  // 일정 길이 이상 입력했는데 권장 패턴과 다르면 안내 (제출은 차단하지 않음).
  const showFormatHint = trimmed.length >= 4 && !isLikelyKoreanPlate(trimmed);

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

        {/* 실제 차량번호판 모양 — 흰 배경 + 검은 글자, 두꺼운 외곽선.
            입력 직관성을 높이고 키오스크 화면에서 시선이 자연스럽게 모인다. */}
        <input
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          autoFocus
          inputMode="text"
          placeholder="12가3456"
          className="w-full h-24 px-6 text-4xl text-center tracking-[0.15em] font-bold rounded-2xl bg-white text-zinc-900 placeholder:text-zinc-400 border-4 border-zinc-800 focus:border-sky-500 focus:outline-none focus:ring-4 focus:ring-sky-500/20 transition-all disabled:opacity-60"
          disabled={isSubmitting}
        />

        <div className="min-h-6 mt-2">
          {errorMessage ? (
            <p className="text-rose-400 text-sm">{errorMessage}</p>
          ) : showFormatHint ? (
            <p className="text-amber-300 text-xs">
              번호판 형식이 일반적이지 않습니다 (예: 12가3456, 서울12가3456). 그대로 진행할 수 있습니다.
            </p>
          ) : null}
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
