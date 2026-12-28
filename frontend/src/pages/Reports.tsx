import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { ReportSummary } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { Download, FileText, Printer } from 'lucide-react';

export const Reports: React.FC = () => {
  const [hours, setHours] = useState<number>(24);
  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const loadSummary = useCallback(async () => {
    try {
      setLoading(true);
      const res = await api.get<ReportSummary>(`/reports/summary?hours=${hours}`);
      setSummary(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [hours]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const handleExport = async (format: 'csv' | 'json' | 'html') => {
    try {
      const res = await api.get(`/reports/export?format=${format}&hours=${hours}`, {
        responseType: 'blob',
      });
      const mimeMap: Record<string, string> = {
        csv: 'text/csv;charset=utf-8;',
        json: 'application/json;charset=utf-8;',
        html: 'text/html;charset=utf-8;',
      };
      const blob = new Blob([res.data], { type: mimeMap[format] });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `health-report-${hours}h.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      alert(`Failed to export ${format.toUpperCase()} report`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100">Performance & Availability Reports</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">Historical metrics aggregation, compliance uptime SLAs and outage summaries</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={hours}
            onChange={(e) => setHours(Number(e.target.value))}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-slate-900 dark:text-slate-200 rounded-lg text-sm"
          >
            <option value={24}>Last 24 Hours</option>
            <option value={168}>Last 7 Days</option>
            <option value={720}>Last 30 Days</option>
          </select>
          <button
            onClick={() => handleExport('csv')}
            className="flex items-center gap-1.5 px-3 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition"
          >
            <Download className="w-4 h-4" />
            CSV
          </button>
          <button
            onClick={() => handleExport('json')}
            className="flex items-center gap-1.5 px-3 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-200 dark:border-slate-700 rounded-lg text-sm font-medium transition"
          >
            <FileText className="w-4 h-4" />
            JSON
          </button>
          <button
            onClick={() => handleExport('html')}
            className="flex items-center gap-1.5 px-3 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-200 dark:border-slate-700 rounded-lg text-sm font-medium transition"
          >
            <Download className="w-4 h-4" />
            HTML Report
          </button>
          <button
            onClick={() => window.print()}
            className="flex items-center gap-1.5 px-3 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-200 dark:border-slate-700 rounded-lg text-sm font-medium transition"
          >
            <Printer className="w-4 h-4" />
            Print / PDF
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 shadow-sm">
          <p className="text-xs text-slate-600 dark:text-slate-400 font-medium">Availability SLA</p>
          <p className="text-2xl sm:text-3xl font-bold text-emerald-600 dark:text-emerald-400 mt-2">{summary?.average_uptime_percentage ?? 100}%</p>
          <p className="text-xs text-slate-500 mt-1">{summary?.report_period || 'Live Snapshot'}</p>
        </div>
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 shadow-sm">
          <p className="text-xs text-slate-600 dark:text-slate-400 font-medium">Mean Time To Recovery</p>
          <p className="text-2xl sm:text-3xl font-bold text-cyan-600 dark:text-cyan-400 mt-2">{summary?.mean_time_to_recovery_minutes ?? 0}m</p>
          <p className="text-xs text-slate-500 mt-1">
            Resolved incidents: {summary?.resolved_incidents ?? 0} / Open: {summary?.open_incidents ?? 0}
          </p>
        </div>
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 shadow-sm">
          <p className="text-xs text-slate-600 dark:text-slate-400 font-medium">Window Alerts</p>
          <p className="text-2xl sm:text-3xl font-bold text-amber-600 dark:text-amber-400 mt-2">{summary?.total_alerts ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">
            Critical: {summary?.critical_alerts ?? 0} • Warning: {summary?.warning_alerts ?? 0}
          </p>
        </div>
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 shadow-sm">
          <p className="text-xs text-slate-600 dark:text-slate-400 font-medium">Telemetry Samples</p>
          <p className="text-2xl sm:text-3xl font-bold text-blue-600 dark:text-blue-400 mt-2">{summary?.window_metrics_collected ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Offline hosts: {summary?.total_outages ?? 0}</p>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="p-4 sm:p-5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-base">Per-Host Resource & SLA Breakdown</h3>
            <p className="text-xs text-slate-600 dark:text-slate-400">Aggregated averages for {summary?.report_period || 'selected period'}</p>
          </div>
          {loading && <span className="text-xs text-slate-500">Refreshing...</span>}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-700 dark:text-slate-300 whitespace-nowrap">
            <thead className="bg-slate-100/80 dark:bg-slate-950/50 text-xs uppercase font-medium text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 sm:px-6 py-3">Host</th>
                <th className="px-4 sm:px-6 py-3">Status</th>
                <th className="px-4 sm:px-6 py-3">Polls</th>
                <th className="px-4 sm:px-6 py-3">Avg CPU</th>
                <th className="px-4 sm:px-6 py-3">Avg RAM</th>
                <th className="px-4 sm:px-6 py-3">Avg Disk</th>
                <th className="px-4 sm:px-6 py-3">Active Alerts</th>
                <th className="px-4 sm:px-6 py-3 text-right">SLA %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {!summary || summary.servers.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 sm:px-6 py-8 text-center text-slate-500 whitespace-normal">
                    No servers registered yet.
                  </td>
                </tr>
              ) : (
                summary.servers.map((row) => (
                  <tr key={row.server_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition">
                    <td className="px-4 sm:px-6 py-4">
                      <Link to={`/servers/${row.server_id}`} className="font-medium text-blue-600 dark:text-blue-400 hover:underline">
                        {row.name}
                      </Link>
                      <p className="text-[11px] font-mono text-slate-500">{row.hostname}</p>
                    </td>
                    <td className="px-4 sm:px-6 py-4"><StatusBadge status={row.status} /></td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{row.checks_count}</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{row.avg_cpu_percent}%</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{row.avg_memory_percent}%</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{row.avg_disk_percent}%</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{row.active_alerts}</td>
                    <td className="px-4 sm:px-6 py-4 text-right font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400">
                      {row.uptime_percentage}%
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
