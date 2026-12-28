import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { useAssistant } from '../contexts/AssistantContext';
import { useTheme } from '../contexts/ThemeContext';
import { buildTelemetryWsUrl, useWebSocket } from '../hooks/useWebSocket';
import { Alert, OverviewStats, Server, TimeseriesPoint } from '../types';
import { StatCard } from '../components/StatCard';
import { StatusBadge } from '../components/StatusBadge';
import {
  Server as ServerIcon,
  CheckCircle2,
  AlertTriangle,
  Flame,
  Plus,
  RefreshCw,
  Activity,
  Wifi,
  Bot
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer
} from 'recharts';

export const Dashboard: React.FC = () => {
  const { token, hasPermission } = useAuth();
  const { openDrawer } = useAssistant();
  const { isDark } = useTheme();
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [servers, setServers] = useState<Server[]>([]);
  const [series, setSeries] = useState<TimeseriesPoint[]>([]);
  const [recentAlerts, setRecentAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const { data: wsEvent, isConnected: wsConnected } = useWebSocket(buildTelemetryWsUrl(token));

  const fetchDashboardData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const [overviewRes, serversRes, tsRes, alertsRes] = await Promise.all([
        api.get<OverviewStats>('/monitoring/overview'),
        api.get<Server[]>('/servers'),
        api.get<TimeseriesPoint[]>('/monitoring/timeseries?limit=30'),
        api.get<Alert[]>('/alerts?status=active&limit=5'),
      ]);
      setStats(overviewRes.data);
      setServers(serversRes.data);
      setSeries(tsRes.data);
      setRecentAlerts(alertsRes.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to fetch dashboard monitoring data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboardData();
    const interval = setInterval(fetchDashboardData, 15000);
    return () => clearInterval(interval);
  }, [fetchDashboardData]);

  useEffect(() => {
    if (wsEvent?.type === 'telemetry_update') {
      fetchDashboardData();
    }
  }, [wsEvent, fetchDashboardData]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
            <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100">Infrastructure Overview</h2>
            <span
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                wsConnected
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-700 dark:bg-emerald-950/60 dark:border-emerald-800 dark:text-emerald-400'
                  : 'bg-slate-100 border-slate-200 text-slate-600 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-400'
              }`}
              title={wsConnected ? 'WebSocket live push active' : 'Polling every 15s'}
            >
              <Wifi className="w-3 h-3" />
              {wsConnected ? 'Live Stream' : '15s Poll'}
            </span>
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-400">Real-time health telemetry across monitored Linux hosts</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          <button
            type="button"
            onClick={openDrawer}
            className="flex items-center gap-2 px-3.5 py-2 bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 dark:bg-blue-600/15 dark:hover:bg-blue-600/25 dark:text-blue-300 dark:border-blue-500/30 rounded-lg text-sm font-medium transition"
          >
            <Bot className="w-4 h-4" />
            Ask AI
          </button>
          <button
            onClick={fetchDashboardData}
            className="flex items-center gap-2 px-3.5 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-300 dark:border-slate-700 rounded-lg text-sm font-medium transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          {hasPermission('servers:create') && (
            <Link
              to="/servers/add"
              className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium shadow-sm transition"
            >
              <Plus className="w-4 h-4" />
              Add Server
            </Link>
          )}
        </div>
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 dark:bg-rose-950/50 dark:border-rose-800/80 rounded-xl p-4 dark:text-rose-200 text-sm flex flex-wrap items-center justify-between gap-2">
          <span>{error}</span>
          <button onClick={fetchDashboardData} className="underline hover:text-rose-950 dark:hover:text-white">Retry</button>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <StatCard
          title="Total Monitored"
          value={stats?.total_servers ?? 0}
          subtitle="Registered Linux endpoints"
          icon={<ServerIcon className="w-5 h-5" />}
          color="blue"
        />
        <StatCard
          title="Online & Healthy"
          value={stats?.online_servers ?? 0}
          subtitle="Responding within safe thresholds"
          icon={<CheckCircle2 className="w-5 h-5" />}
          color="emerald"
        />
        <StatCard
          title="Active Alerts"
          value={stats?.active_alerts ?? 0}
          subtitle="Breaching warning or critical thresholds"
          icon={<AlertTriangle className="w-5 h-5" />}
          color="amber"
        />
        <StatCard
          title="Open Incidents"
          value={stats?.open_incidents ?? 0}
          subtitle="Requiring administrator investigation"
          icon={<Flame className="w-5 h-5" />}
          color="rose"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 sm:gap-6">
        <div className="lg:col-span-2 min-w-0 bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 shadow-sm">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
            <div>
              <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-base">Cluster Aggregate Telemetry</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400">Live CPU, Memory, and Disk % recorded from polled nodes</p>
            </div>
            <div className="flex flex-wrap items-center gap-3 sm:gap-4 text-xs font-medium">
              <span className="flex items-center gap-1.5 text-blue-600 dark:text-blue-400">
                <span className="w-2.5 h-2.5 rounded-full bg-blue-500" /> CPU %
              </span>
              <span className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> RAM %
              </span>
              <span className="flex items-center gap-1.5 text-amber-600 dark:text-amber-400">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Disk %
              </span>
            </div>
          </div>

          {series.length === 0 ? (
            <div className="h-56 sm:h-64 flex flex-col items-center justify-center text-center px-4 text-slate-500 border border-dashed border-slate-300 dark:border-slate-800 rounded-lg">
              <Activity className="w-7 h-7 mb-2 text-slate-400 dark:text-slate-600" />
              <p className="text-sm">No telemetry samples collected yet.</p>
              <Link to="/monitoring" className="text-xs text-blue-600 dark:text-blue-400 hover:underline mt-1">
                Go to Monitoring to poll a server →
              </Link>
            </div>
          ) : (
            <div className="h-56 sm:h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={series}>
                  <defs>
                    <linearGradient id="cpuGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="memGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={isDark ? '#1e293b' : '#e2e8f0'} />
                  <XAxis dataKey="time" stroke={isDark ? '#64748b' : '#475569'} fontSize={12} tickLine={false} />
                  <YAxis stroke={isDark ? '#64748b' : '#475569'} fontSize={12} tickLine={false} domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: isDark ? '#0f172a' : '#ffffff',
                      borderColor: isDark ? '#334155' : '#cbd5e1',
                      color: isDark ? '#f1f5f9' : '#0f172a',
                      borderRadius: '8px',
                    }}
                  />
                  <Area type="monotone" dataKey="cpu" stroke="#3b82f6" fillOpacity={1} fill="url(#cpuGradient)" strokeWidth={2} />
                  <Area type="monotone" dataKey="memory" stroke="#10b981" fillOpacity={1} fill="url(#memGradient)" strokeWidth={2} />
                  <Area type="monotone" dataKey="disk" stroke="#f59e0b" fillOpacity={0.12} fill="#f59e0b" strokeWidth={1.5} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="min-w-0 bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 flex flex-col justify-between shadow-sm">
          <div>
            <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-base mb-1">Fleet State & Alerts</h3>
            <p className="text-xs text-slate-600 dark:text-slate-400 mb-4">Operational status categorization</p>

            <div className="space-y-2.5">
              <div className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Online
                </span>
                <span className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">{stats?.online_servers ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Warning
                </span>
                <span className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">{stats?.warning_servers ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-500" /> Critical / Offline
                </span>
                <span className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                  {(stats?.offline_servers ?? 0) + (stats?.critical_servers ?? 0)}
                </span>
              </div>
            </div>

            {recentAlerts.length > 0 && (
              <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-rose-600 dark:text-rose-400">Recent Active Alerts</span>
                  <Link to="/alerts" className="text-[11px] text-blue-600 dark:text-blue-400 hover:underline">Manage →</Link>
                </div>
                {recentAlerts.slice(0, 3).map((a) => (
                  <div key={a.id} className="text-xs p-2 rounded bg-rose-50 border border-rose-200 text-rose-800 dark:bg-rose-950/30 dark:border-rose-900/50 dark:text-rose-200 truncate">
                    [{a.severity.toUpperCase()}] {a.message}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500">
            {wsConnected
              ? 'Connected via WebSocket for instant telemetry pushes.'
              : 'Dashboard refreshes every 15s from live DB telemetry.'}
          </div>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="p-4 sm:p-5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-base">Monitored Remote Hosts</h3>
            <p className="text-xs text-slate-600 dark:text-slate-400">Configured SSH connectivity and status check</p>
          </div>
          <Link to="/servers" className="text-xs font-medium text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300 whitespace-nowrap">
            View all servers →
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-700 dark:text-slate-300 whitespace-nowrap">
            <thead className="bg-slate-100/80 dark:bg-slate-950/50 text-xs uppercase font-medium text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 sm:px-6 py-3">Server Name</th>
                <th className="px-4 sm:px-6 py-3">Endpoint</th>
                <th className="px-4 sm:px-6 py-3">Auth Type</th>
                <th className="px-4 sm:px-6 py-3">Status</th>
                <th className="px-4 sm:px-6 py-3">Last Polled</th>
                <th className="px-4 sm:px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {servers.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 sm:px-6 py-8 text-center text-slate-500 whitespace-normal">
                    No servers registered yet. Click &quot;Add Server&quot; to begin remote health monitoring.
                  </td>
                </tr>
              ) : (
                servers.slice(0, 5).map((server) => (
                  <tr key={server.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition">
                    <td className="px-4 sm:px-6 py-4 font-medium text-slate-900 dark:text-slate-100 flex items-center gap-2">
                      <ServerIcon className="w-4 h-4 text-slate-400 dark:text-slate-500 flex-shrink-0" />
                      {server.name}
                    </td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs text-slate-600 dark:text-slate-400">
                      {server.ssh_username}@{server.hostname}:{server.ssh_port}
                    </td>
                    <td className="px-4 sm:px-6 py-4 text-xs">
                      <span className="uppercase font-mono bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 px-2 py-0.5 rounded">
                        {server.auth_type}
                      </span>
                    </td>
                    <td className="px-4 sm:px-6 py-4">
                      <StatusBadge status={server.status} />
                    </td>
                    <td className="px-4 sm:px-6 py-4 text-xs text-slate-600 dark:text-slate-400">
                      {server.last_check_at ? new Date(server.last_check_at).toLocaleTimeString() : 'Never'}
                    </td>
                    <td className="px-4 sm:px-6 py-4 text-right">
                      <Link
                        to={`/servers/${server.id}`}
                        className="text-xs font-medium text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300"
                      >
                        Inspect →
                      </Link>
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
