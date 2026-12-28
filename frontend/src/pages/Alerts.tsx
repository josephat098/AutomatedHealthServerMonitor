import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { Alert } from '../types';
import { RefreshCw } from 'lucide-react';

export const Alerts: React.FC = () => {
  const { hasPermission } = useAuth();
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const canAcknowledge = hasPermission('alerts:acknowledge');

  const fetchAlerts = useCallback(async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams();
      if (statusFilter !== 'all') params.set('status', statusFilter);
      if (severityFilter !== 'all') params.set('severity', severityFilter);
      const qs = params.toString();
      const url = qs ? `/alerts?${qs}` : '/alerts';
      const res = await api.get<Alert[]>(url);
      setAlerts(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter]);

  const acknowledgeAlert = async (id: number) => {
    try {
      await api.put(`/alerts/${id}/acknowledge`);
      await fetchAlerts();
    } catch {
      alert('Failed to acknowledge alert');
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [fetchAlerts]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg sm:text-xl font-bold text-slate-100">Threshold Breaches & Alerts</h2>
          <p className="text-sm text-slate-400">View triggered events, threshold violations, and manage acknowledgements</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-3 py-2 bg-slate-900 border border-slate-700 text-slate-200 rounded-lg text-sm"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 bg-slate-900 border border-slate-700 text-slate-200 rounded-lg text-sm"
          >
            <option value="all">All Statuses</option>
            <option value="active">Active</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </select>
          <button
            onClick={fetchAlerts}
            className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm font-medium border border-slate-700 transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-300 whitespace-nowrap">
            <thead className="bg-slate-950/50 text-xs uppercase font-medium text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-4 sm:px-6 py-3">Severity</th>
                <th className="px-4 sm:px-6 py-3">Server</th>
                <th className="px-4 sm:px-6 py-3">Metric</th>
                <th className="px-4 sm:px-6 py-3">Current / Threshold</th>
                <th className="px-4 sm:px-6 py-3">Message</th>
                <th className="px-4 sm:px-6 py-3">Status</th>
                <th className="px-4 sm:px-6 py-3">Triggered At</th>
                <th className="px-4 sm:px-6 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {alerts.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 sm:px-6 py-10 text-center text-slate-500 whitespace-normal">
                    No alerts matching filter. All systems operational within safe parameters.
                  </td>
                </tr>
              ) : (
                alerts.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-800/40 transition">
                    <td className="px-4 sm:px-6 py-4">
                      <span className={`px-2 py-0.5 rounded text-xs uppercase font-bold ${
                        a.severity === 'critical'
                          ? 'bg-rose-950 text-rose-400 border border-rose-800'
                          : 'bg-amber-950 text-amber-400 border border-amber-800'
                      }`}>
                        {a.severity}
                      </span>
                    </td>
                    <td className="px-4 sm:px-6 py-4 text-xs">
                      <Link to={`/servers/${a.server_id}`} className="text-blue-400 hover:underline font-medium">
                        {a.server_name || `Server #${a.server_id}`}
                      </Link>
                    </td>
                    <td className="px-4 sm:px-6 py-4 font-medium text-slate-200">{a.metric_name}</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{a.current_value}% / {a.threshold_value}%</td>
                    <td className="px-4 sm:px-6 py-4 text-xs text-slate-300 max-w-xs truncate" title={a.message}>{a.message}</td>
                    <td className="px-4 sm:px-6 py-4 text-xs capitalize">{a.status}</td>
                    <td className="px-4 sm:px-6 py-4 text-xs text-slate-400">{new Date(a.created_at).toLocaleString()}</td>
                    <td className="px-4 sm:px-6 py-4 text-right">
                      {canAcknowledge && a.status === 'active' && (
                        <button
                          onClick={() => acknowledgeAlert(a.id)}
                          className="px-3 py-1 bg-blue-600/20 text-blue-400 border border-blue-500/30 hover:bg-blue-600/30 rounded text-xs transition"
                        >
                          Acknowledge
                        </button>
                      )}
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
