import React from 'react';
import { ServerStatus } from '../types';

interface StatusBadgeProps {
  status: ServerStatus;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status }) => {
  const styles: Record<ServerStatus, { bg: string; text: string; dot: string; label: string }> = {
    online: { bg: 'bg-emerald-950/60 border-emerald-800/60', text: 'text-emerald-400', dot: 'bg-emerald-400', label: 'Online' },
    offline: { bg: 'bg-rose-950/60 border-rose-800/60', text: 'text-rose-400', dot: 'bg-rose-400', label: 'Offline' },
    warning: { bg: 'bg-amber-950/60 border-amber-800/60', text: 'text-amber-400', dot: 'bg-amber-400', label: 'Warning' },
    critical: { bg: 'bg-red-950/60 border-red-800/60', text: 'text-red-400', dot: 'bg-red-500 animate-pulse', label: 'Critical' },
    unknown: { bg: 'bg-slate-800/60 border-slate-700/60', text: 'text-slate-400', dot: 'bg-slate-400', label: 'Unknown' },
  };

  const style = styles[status] || styles.unknown;

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${style.bg} ${style.text}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
};
