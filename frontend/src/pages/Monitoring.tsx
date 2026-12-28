import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { buildTelemetryWsUrl, useWebSocket } from '../hooks/useWebSocket';
import { PollResult, Server, ServerMetric } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { formatUptime } from '../utils/formatters';
import { Activity, AlertTriangle, Play, RefreshCw, Wifi, Zap } from 'lucide-react';

export const Monitoring: React.FC = () => {
  const { token, hasPermission } = useAuth();
  const [servers, setServers] = useState<Server[]>([]);
  const [latestMetrics, setLatestMetrics] = useState<Record<number, ServerMetric>>({});
  const [loading, setLoading] = useState(true);
  const [pollingId, setPollingId] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const canPoll = hasPermission('servers:test_connection');

  const { data: wsEvent, isConnected: wsConnected } = useWebSocket(buildTelemetryWsUrl(token));

  const fetchLiveTelemetry = useCallback(async () => {
    try {
      setLoading(true);
      const [serversRes, latestRes] = await Promise.all([
        api.get<Server[]>('/servers'),
        api.get<Record<string, ServerMetric>>('/monitoring/latest'),
      ]);
      setServers(serversRes.data);
      const mapped: Record<number, ServerMetric> = {};
      Object.entries(latestRes.data || {}).forEach(([k, v]) => {
        mapped[Number(k)] = v;
      });
      setLatestMetrics(mapped);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, []);

  const handlePoll = async (serverId: number, simulate: boolean, profile: 'normal' | 'critical' = 'normal') => {
    try {
      setPollingId(serverId);
      setNotice(null);
      const res = await api.post<PollResult>(
        `/monitoring/${serverId}/poll?simulate=${simulate}&profile=${profile}`
      );
      const result = res.data;
      setNotice(
        `${result.message}${result.alerts_triggered > 0 ? ` — ${result.alerts_triggered} alert(s) triggered!` : ''}`
      );
      await fetchLiveTelemetry();
    } catch (err: any) {
      setNotice(err.response?.data?.detail || 'Polling request failed');
    } finally {
      setPollingId(null);
    }
  };

  useEffect(() => {
    fetchLiveTelemetry();
    const interval = setInterval(fetchLiveTelemetry, 15000);
    return () => clearInterval(interval);
  }, [fetchLiveTelemetry]);

  useEffect(() => {
    if (wsEvent?.type === 'telemetry_update') {
      fetchLiveTelemetry();
    }
  }, [wsEvent, fetchLiveTelemetry]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
            <h2 className="text-lg sm:text-xl font-bold text-slate-100">Live Resource Telemetry</h2>
            <span
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                wsConnected
                  ? 'bg-emerald-950/60 border-emerald-800 text-emerald-400'
                  : 'bg-slate-800 border-slate-700 text-slate-400'
              }`}
            >
              <Wifi className="w-3 h-3" />
              {wsConnected ? 'Live Stream' : '15s Poll'}
            </span>
          </div>
          <p className="text-sm text-slate-400">Real-time CPU, memory, disk metrics and instant threshold checks</p>
        </div>
        <button
          onClick={fetchLiveTelemetry}
          className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Stream
        </button>
      </div>

      {notice && (
        <div className="p-3.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <span>{notice}</span>
          <Link to="/alerts" className="text-blue-400 hover:underline sm:ml-3 flex items-center gap-1 whitespace-nowrap">
            <AlertTriangle className="w-3.5 h-3.5" /> View Alerts
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-6">
        {servers.map((s) => {
          const metric = latestMetrics[s.id];
          const isBusy = pollingId === s.id;
          return (
            <div key={s.id} className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 sm:p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <Link to={`/servers/${s.id}`} className="font-semibold text-slate-200 hover:text-blue-400 truncate">
                  {s.name}
                </Link>
                <div className="flex-shrink-0">
                  <StatusBadge status={s.status} />
                </div>
              </div>
              <p className="font-mono text-xs text-slate-500 break-all">
                {s.ssh_username}@{s.hostname}:{s.ssh_port}
              </p>

              {metric ? (
                <div className="space-y-2.5 pt-2 border-t border-slate-800">
                  <div>
                    <div className="flex justify-between text-xs text-slate-400 mb-1">
                      <span>CPU</span>
                      <span className="font-mono text-slate-200">{metric.cpu_usage_percent}%</span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-1.5">
                      <div className="bg-blue-500 h-1.5 rounded-full" style={{ width: `${Math.min(metric.cpu_usage_percent, 100)}%` }} />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between text-xs text-slate-400 mb-1">
                      <span>Memory</span>
                      <span className="font-mono text-slate-200">{metric.memory_usage_percent}%</span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-1.5">
                      <div className="bg-emerald-500 h-1.5 rounded-full" style={{ width: `${Math.min(metric.memory_usage_percent, 100)}%` }} />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between text-xs text-slate-400 mb-1">
                      <span>Disk</span>
                      <span className="font-mono text-slate-200">{metric.disk_usage_percent}%</span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-1.5">
                      <div className="bg-amber-500 h-1.5 rounded-full" style={{ width: `${Math.min(metric.disk_usage_percent, 100)}%` }} />
                    </div>
                  </div>
                  <div className="flex justify-between text-xs text-slate-400 pt-1">
                    <span>Uptime / Load</span>
                    <span className="font-mono text-slate-300">
                      {formatUptime(metric.uptime_seconds)}
                      {metric.load_avg_1m !== undefined && metric.load_avg_1m !== null ? ` (${metric.load_avg_1m})` : ''}
                    </span>
                  </div>
                </div>
              ) : (
                <div className="py-4 text-center text-xs text-slate-500 border-t border-slate-800">
                  <Activity className="w-4 h-4 mx-auto mb-1 text-slate-600" />
                  No metrics polled yet
                </div>
              )}

              {canPoll && (
                <div className="pt-3 border-t border-slate-800 flex items-center gap-2">
                  <button
                    onClick={() => handlePoll(s.id, false)}
                    disabled={isBusy}
                    className="flex-1 flex items-center justify-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-xs font-medium transition"
                  >
                    <Play className="w-3.5 h-3.5" /> {isBusy ? 'Polling...' : 'Poll SSH'}
                  </button>
                  <button
                    onClick={() => handlePoll(s.id, true, 'critical')}
                    disabled={isBusy}
                    className="flex items-center justify-center gap-1 px-3 py-1.5 bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 border border-amber-500/30 disabled:opacity-50 rounded-lg text-xs font-medium transition"
                    title="Simulate threshold breach to verify alerts"
                  >
                    <Zap className="w-3.5 h-3.5" /> Spike Test
                  </button>
                </div>
              )}
            </div>
          );
        })}
        {servers.length === 0 && (
          <div className="col-span-full py-12 text-center text-slate-500 bg-slate-900/40 border border-slate-800 rounded-xl">
            No active servers to monitor. <Link to="/servers/add" className="text-blue-400 hover:underline">Add a server →</Link>
          </div>
        )}
      </div>
    </div>
  );
};
