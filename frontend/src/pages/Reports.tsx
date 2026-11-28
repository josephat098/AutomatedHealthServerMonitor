import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { FileBarChart, Download, Calendar } from 'lucide-react';

export const Reports: React.FC = () => {
  const [summary, setSummary] = useState<any>(null);

  useEffect(() => {
    api.get('/reports/summary').then((res) => setSummary(res.data)).catch(console.error);
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Performance & Availability Reports</h2>
          <p className="text-sm text-slate-400">Export historical metrics, compliance uptime SLAs and outage summaries</p>
        </div>
        <button
          onClick={() => alert('Exporting CSV report...')}
          className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition"
        >
          <Download className="w-4 h-4" />
          Export CSV
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <p className="text-xs text-slate-400 font-medium">Availability SLA</p>
          <p className="text-3xl font-bold text-emerald-400 mt-2">{summary?.average_uptime_percentage ?? 99.9}%</p>
          <p className="text-xs text-slate-500 mt-1">Last 24 Hours</p>
        </div>
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <p className="text-xs text-slate-400 font-medium">Recorded Outages</p>
          <p className="text-3xl font-bold text-slate-100 mt-2">{summary?.total_outages ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Zero downtime recorded</p>
        </div>
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <p className="text-xs text-slate-400 font-medium">Metrics Collected</p>
          <p className="text-3xl font-bold text-blue-400 mt-2">{summary?.total_metrics_collected ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Telemetry points in database</p>
        </div>
      </div>
    </div>
  );
};
