import type { ReactNode } from 'react';

import Button from '@/components/ui/Button';

interface Props {
  variant: 'success' | 'error';
  title: string;
  description?: string;
  children?: ReactNode;
  primaryLabel?: string;
  onPrimary: () => void;
}

export default function ResultCard({
  variant,
  title,
  description,
  children,
  primaryLabel = '확인',
  onPrimary,
}: Props) {
  const icon = variant === 'success' ? '✅' : '⚠️';
  const titleColor = variant === 'success' ? 'text-emerald-400' : 'text-rose-400';

  return (
    <div className="min-h-screen bg-zinc-950 text-white flex items-center justify-center p-6">
      <div className="w-full max-w-2xl bg-zinc-900 rounded-2xl p-10 shadow-2xl text-center">
        <div className="text-7xl mb-6">{icon}</div>
        <h2 className={`text-3xl font-bold mb-3 ${titleColor}`}>{title}</h2>
        {description && <p className="text-zinc-400 mb-6">{description}</p>}
        {children && <div className="mb-8">{children}</div>}
        <Button variant="primary" size="lg" onClick={onPrimary} className="w-full">
          {primaryLabel}
        </Button>
      </div>
    </div>
  );
}
