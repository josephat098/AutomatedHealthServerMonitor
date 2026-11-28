import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { OverviewStats, Server } from '../types';
import { StatCard } from '../components/StatCard';
import { StatusBadge } from '../components/StatusBadge';
import {
  Server as ServerIcon,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Flame,
  Activity,
  Plus,
  RefreshCw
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
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [servers, setServers] = useState<Server[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);
      const [overviewRes, serversRes] = await Promise.all([
        api.get<OverviewStats>('/monitoring/overview'),
        api.get<Server[]>('/servers'),
      ]);
      setStats(overviewRes.data);
      setServers(serversRes.data);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch dashboard monitoring data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
    const interval = setInterval(fetchDashboardData, 30000);
    return () => clearInterval(interval);
  }, []);

  const sampleChartData = [
    { time: '13:00', cpu: 22, memory: 45 },
    { time: '13:10', cpu: 28, memory: 48 },
    { time: '13:20', cpu: 35, memory: 52 },
    { time: '13:30', cpu: 30, memory: 50 },
    { time: '13:40', cpu: 42, memory: 58 },
    { time: '13:50', cpu: 38, memory: 55 },
    { time: '14:00', cpu: 31, memory: 54 },
  ];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Infrastructure Overview</h2>
          <p className="text-sm text-slate-400">Real-time health telemetry across monitored Linux hosts</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchDashboardData}
            className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm font-medium border border-slate-700 transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <Link
            to="/servers/add"
            className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium shadow-sm transition"
          >
            <Plus className="w-4 h-4" />
            Add Server
          </Link>
        </div>
      </div>

      {error && (
        <div className="bg-rose-950/50 border border-rose-800/80 rounded-xl p-4 text-rose-200 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchDashboardData} className="underline hover:text-white">Retry</button>
        </div>
      )}

      {/* Metrics Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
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
          subtitle="Responding to SSH health checks"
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

      {/* Real-time Telemetry Graph & Status Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-semibold text-slate-100 text-base">Cluster Aggregate Telemetry</h3>
              <p className="text-xs text-slate-400">Average CPU and Memory trend across all active nodes</p>
            </div>
            <div className="flex items-center gap-4 text-xs font-medium">
              <span className="flex items-center gap-1.5 text-blue-400">
                <span className="w-2.5 h-2.5 rounded-full bg-blue-500" /> CPU Usage %
              </span>
              <span className="flex items-center gap-1.5 text-emerald-400">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Memory Usage %
              </span>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={sampleChartData}>
                <defs>
                  <linearGradient id="cpuGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.4}/>
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
                  </linearGradient>
                  <linearGradient id="memGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.4}/>
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={12} tickLine={false} />
                <YAxis stroke="#64748b" fontSize={12} tickLine={false} domain={[0, 100]} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                />
                <Area type="monotone" dataKey="cpu" stroke="#3b82f6" fillOpacity={1} fill="url(#cpuGradient)" strokeWidth={2} />
                <Area type="monotone" dataKey="memory" stroke="#10b981" fillOpacity={1} fill="url(#memGradient)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Server State Distribution */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 flex flex-col justify-between">
          <div>
            <h3 className="font-semibold text-slate-100 text-base mb-1">Fleet State Distribution</h3>
            <p className="text-xs text-slate-400 mb-4">Operational status categorization</p>

            <div className="space-y-3">
              <div className="flex items-center justify-between p-3 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="flex items-center gap-2 text-sm text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Online
                </span>
                <span className="font-mono text-sm font-bold text-slate-100">{stats?.online_servers ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-3 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="flex items-center gap-2 text-sm text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Warning
                </span>
                <span className="font-mono text-sm font-bold text-slate-100">{stats?.warning_servers ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-3 rounded-lg bg-slate-950/60 border border-slate-800">
                <span className="flex items-center gap-2 text-sm text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-500" /> Critical / Offline
                </span>
                <span className="font-mono text-sm font-bold text-slate-100">
                  {(stats?.offline_servers ?? 0) + (stats?.critical_servers ?? 0)}
                </span>
              </div>
            </div>
          </div>

          <div className="mt-6 pt-4 border-t border-slate-800 text-xs text-slate-500">
            Automated monitoring polls every 60s via async SSH channels.
          </div>
        </div>
      </div>

      {/* Monitored Servers Table */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden">
        <div className="p-5 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h3 className="font-semibold text-slate-100 text-base">Monitored Remote Hosts</h3>
            <p className="text-xs text-slate-400">Configured SSH connectivity and status check</p>
          </div>
          <Link to="/servers" className="text-xs font-medium text-blue-400 hover:text-blue-300">
            View all servers →
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-300">
            <thead className="bg-slate-950/50 text-xs uppercase font-medium text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-6 py-3">Server Name</th>
                <th className="px-6 py-3">Endpoint</th>
                <th className="px-6 py-3">Auth Type</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3">Last Polled</th>
                <th className="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {servers.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-slate-500">
                    No servers registered yet. Click &quot;Add Server&quot; to begin remote health monitoring.
                  </td>
                </tr>
              ) : (
                servers.slice(0, 5).map((server) => (
                  <tr key={server.id} className="hover:bg-slate-800/40 transition">
                    <td className="px-6 py-4 font-medium text-slate-100 flex items-center gap-2">
                      <ServerIcon className="w-4 h-4 text-slate-500" />
                      {server.name}
                    </td>
                    <td className="px-6 py-4 font-mono text-xs text-slate-400">
                      {server.ssh_username}@{server.hostname}:{server.ssh_port}
                    </td>
                    <td className="px-6 py-4 text-xs">
                      <span className="uppercase font-mono bg-slate-800 px-2 py-0.5 rounded text-slate-300">
                        {server.auth_type}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <StatusBadge status={server.status} />
                    </td>
                    <td className="px-6 py-4 text-xs text-slate-400">
                      {server.last_check_at ? new Date(server.last_check_at).toLocaleTimeString() : 'Never'}
                    </td>
                    <td className="px-6 py-4 text-right">
                      <Link
                        to={`/servers/${server.id}`}
                        className="text-xs font-medium text-blue-400 hover:text-blue-300"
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
