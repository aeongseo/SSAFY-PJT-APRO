import { AlertTriangle, CheckCircle2 } from 'lucide-react';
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
  const Icon = variant === 'success' ? CheckCircle2 : AlertTriangle;
  const titleColor = variant === 'success' ? 'text-emerald-600' : 'text-rose-600';
  const iconColor = variant === 'success' ? 'text-emerald-600' : 'text-rose-600';

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex items-center justify-center p-6">
      <div className="w-full max-w-2xl bg-white rounded-2xl p-10 shadow-xl border border-slate-200 text-center">
        <Icon className={`w-20 h-20 mx-auto mb-6 ${iconColor}`} strokeWidth={1.5} aria-hidden="true" />
        <h2 className={`text-3xl font-bold mb-3 ${titleColor}`}>{title}</h2>
        {description && <p className="text-slate-500 mb-6">{description}</p>}
        {children && <div className="mb-8">{children}</div>}
        <Button
          variant="primary"
          size="lg"
          onClick={onPrimary}
          className="w-full bg-sky-600 hover:bg-sky-700"
        >
          {primaryLabel}
        </Button>
      </div>
    </div>
  );
}
