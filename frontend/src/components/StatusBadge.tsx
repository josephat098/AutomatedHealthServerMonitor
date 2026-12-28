import React from 'react';
import { ServerStatus } from '../types';

interface StatusBadgeProps {
  status: ServerStatus;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status }) => {
  const styles: Record<ServerStatus, { bg: string; text: string; dot: string; label: string }> = {
    online: {
      bg: 'bg-emerald-50 border-emerald-200 dark:bg-emerald-950/60 dark:border-emerald-800/60',
      text: 'text-emerald-700 dark:text-emerald-400',
      dot: 'bg-emerald-500 dark:bg-emerald-400',
      label: 'Online',
    },
    offline: {
      bg: 'bg-rose-50 border-rose-200 dark:bg-rose-950/60 dark:border-rose-800/60',
      text: 'text-rose-700 dark:text-rose-400',
      dot: 'bg-rose-500 dark:bg-rose-400',
      label: 'Offline',
    },
    warning: {
      bg: 'bg-amber-50 border-amber-200 dark:bg-amber-950/60 dark:border-amber-800/60',
      text: 'text-amber-700 dark:text-amber-400',
      dot: 'bg-amber-500 dark:bg-amber-400',
      label: 'Warning',
    },
    critical: {
      bg: 'bg-red-50 border-red-200 dark:bg-red-950/60 dark:border-red-800/60',
      text: 'text-red-700 dark:text-red-400',
      dot: 'bg-red-500 animate-pulse',
      label: 'Critical',
    },
    unknown: {
      bg: 'bg-slate-100 border-slate-200 dark:bg-slate-800/60 dark:border-slate-700/60',
      text: 'text-slate-600 dark:text-slate-400',
      dot: 'bg-slate-400',
      label: 'Unknown',
    },
  };

  const style = styles[status] || styles.unknown;

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${style.bg} ${style.text}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
};
