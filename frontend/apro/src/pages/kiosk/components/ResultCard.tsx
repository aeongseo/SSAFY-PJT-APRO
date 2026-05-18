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
  const titleColor = variant === 'success' ? 'text-emerald-400' : 'text-rose-400';
  const iconColor = variant === 'success' ? 'text-emerald-400' : 'text-rose-400';

  return (
    <div className="min-h-screen bg-zinc-950 text-white flex items-center justify-center p-6">
      <div className="w-full max-w-2xl bg-zinc-900 rounded-2xl p-10 shadow-2xl text-center">
        <Icon className={`w-20 h-20 mx-auto mb-6 ${iconColor}`} strokeWidth={1.5} aria-hidden="true" />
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
