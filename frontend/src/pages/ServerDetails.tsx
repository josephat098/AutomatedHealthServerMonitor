import React, { useCallback, useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api, extractApiError } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { useAssistant } from '../contexts/AssistantContext';
import { useTheme } from '../contexts/ThemeContext';
import { buildTelemetryWsUrl, useWebSocket } from '../hooks/useWebSocket';
import { Alert, AlertThreshold, PollResult, Server, ServerMetric } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { formatBytes, formatUptime } from '../utils/formatters';
import {
  ArrowLeft,
  Cpu,
  HardDrive,
  Clock,
  Activity,
  CheckCircle,
  AlertOctagon,
  Play,
  Zap,
  Network,
  Terminal,
  Sliders,
  Save,
  RotateCcw,
  Bot
} from 'lucide-react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer
} from 'recharts';

export const ServerDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { token, hasPermission } = useAuth();
  const { openDrawerWithServer } = useAssistant();
  const { isDark } = useTheme();
  const [server, setServer] = useState<Server | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [latestMetric, setLatestMetric] = useState<ServerMetric | null>(null);
  const [history, setHistory] = useState<ServerMetric[]>([]);
  const [serverAlerts, setServerAlerts] = useState<Alert[]>([]);
  const [thresholdForm, setThresholdForm] = useState<AlertThreshold | null>(null);
  const [thresholdMsg, setThresholdMsg] = useState<string | null>(null);
  const [savingThresholds, setSavingThresholds] = useState(false);

  const [testing, setTesting] = useState(false);
  const [polling, setPolling] = useState(false);
  const [testResult, setTestResult] = useState<any | null>(null);
  const [pollResult, setPollResult] = useState<PollResult | null>(null);

  const canPoll = hasPermission('servers:test_connection');
  const canConfigThresholds = hasPermission('thresholds:configure');
  const { data: wsEvent } = useWebSocket(buildTelemetryWsUrl(token));

  const fetchServerDetails = useCallback(async () => {
    try {
      const serverRes = await api.get<Server>(`/servers/${id}`);
      setServer(serverRes.data);
      setLoadError(null);
      const [latestRes, historyRes, alertsRes, thresholdRes] = await Promise.allSettled([
        api.get<ServerMetric>(`/monitoring/${id}`),
        api.get<ServerMetric[]>(`/monitoring/${id}/history?limit=25`),
        api.get<Alert[]>(`/alerts?server_id=${id}&limit=10`),
        api.get<AlertThreshold>(`/alerts/thresholds?server_id=${id}`),
      ]);
      if (latestRes.status === 'fulfilled') setLatestMetric(latestRes.value.data);
      if (historyRes.status === 'fulfilled') setHistory(historyRes.value.data);
      if (alertsRes.status === 'fulfilled') setServerAlerts(alertsRes.value.data);
      if (thresholdRes.status === 'fulfilled') setThresholdForm(thresholdRes.value.data);
    } catch (err) {
      setLoadError(extractApiError(err, 'Failed to load server details'));
    }
  }, [id]);

  const handleTestConnection = async () => {
    try {
      setTesting(true);
      setTestResult(null);
      const res = await api.post(`/servers/${id}/test-connection`);
      setTestResult(res.data);
      await fetchServerDetails();
    } catch (err: any) {
      setTestResult({
        success: false,
        message: err.response?.data?.detail || err.message || 'Connection test failed',
      });
    } finally {
      setTesting(false);
    }
  };

  const handlePollMetrics = async (simulate: boolean, profile: 'normal' | 'critical' = 'normal') => {
    try {
      setPolling(true);
      setPollResult(null);
      const res = await api.post<PollResult>(
        `/monitoring/${id}/poll?simulate=${simulate}&profile=${profile}`
      );
      setPollResult(res.data);
      await fetchServerDetails();
    } catch (err: any) {
      setPollResult({
        server_id: Number(id),
        success: false,
        status: 'offline',
        simulated: simulate,
        message: err.response?.data?.detail || err.message || 'Metric poll failed',
        alerts_triggered: 0,
      });
    } finally {
      setPolling(false);
    }
  };

  const handleSaveServerThresholds = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!thresholdForm || !id) return;
    try {
      setSavingThresholds(true);
      setThresholdMsg(null);
      await api.post('/alerts/thresholds', { ...thresholdForm, server_id: Number(id) });
      setThresholdMsg('Saved custom alert thresholds for this host.');
      await fetchServerDetails();
    } catch (err: any) {
      setThresholdMsg(extractApiError(err, 'Failed to save server thresholds'));
    } finally {
      setSavingThresholds(false);
    }
  };

  const handleResetServerThresholds = async () => {
    if (!id) return;
    try {
      await api.delete(`/alerts/thresholds/${id}`);
      setThresholdMsg('Reset host thresholds to global defaults.');
      await fetchServerDetails();
    } catch (err: any) {
      setThresholdMsg(err.response?.data?.detail || 'Host is already using global defaults.');
    }
  };

  useEffect(() => {
    fetchServerDetails();
  }, [fetchServerDetails]);

  useEffect(() => {
    if (wsEvent?.type === 'telemetry_update' && String(wsEvent.server_id) === String(id)) {
      fetchServerDetails();
    }
  }, [wsEvent, id, fetchServerDetails]);

  if (loadError) {
    return (
      <div className="space-y-4">
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 dark:bg-rose-950/60 dark:border-rose-800 dark:text-rose-200 text-sm">
          {loadError}
        </div>
        <Link to="/servers" className="inline-flex items-center gap-2 text-xs text-blue-600 dark:text-blue-400 hover:underline">
          <ArrowLeft className="w-4 h-4" /> Back to Servers
        </Link>
      </div>
    );
  }

  if (!server) {
    return <div className="text-slate-600 dark:text-slate-400 text-sm">Loading server details...</div>;
  }

  const chartData = history.map((m) => ({
    time: new Date(m.created_at).toLocaleTimeString(),
    cpu: m.cpu_usage_percent,
    memory: m.memory_usage_percent,
    disk: m.disk_usage_percent,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-start sm:items-center gap-3 min-w-0">
          <Link to="/servers" className="p-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white transition flex-shrink-0">
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 sm:gap-3">
              <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100 break-words">{server.name}</h2>
              <StatusBadge status={server.status} />
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400 font-mono mt-0.5 break-all">
              {server.ssh_username}@{server.hostname}:{server.ssh_port} • Interval: {server.monitoring_interval}s
              {server.tags ? ` • Tags: ${server.tags}` : ''}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => openDrawerWithServer(server.id)}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-blue-50 hover:bg-blue-100 border border-blue-200 text-blue-700 dark:bg-blue-600/15 dark:hover:bg-blue-600/25 dark:border-blue-500/30 dark:text-blue-300 rounded-lg text-xs font-medium transition"
          >
            <Bot className="w-4 h-4" />
            Ask AI
          </button>
          {canPoll && (
            <>
              <button
                onClick={handleTestConnection}
                disabled={testing}
                className="flex items-center gap-2 px-3.5 py-2 bg-white hover:bg-slate-100 border border-slate-300 text-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700 dark:border-slate-700 dark:text-slate-200 rounded-lg text-xs font-medium transition"
              >
                <Activity className={`w-4 h-4 ${testing ? 'animate-spin' : ''}`} />
                {testing ? 'Testing SSH...' : 'Test SSH'}
              </button>
              <button
                onClick={() => handlePollMetrics(false)}
                disabled={polling}
                className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-xs font-medium transition"
              >
                <Play className="w-4 h-4" />
                {polling ? 'Polling...' : 'Poll Metrics (SSH)'}
              </button>
              <button
                onClick={() => handlePollMetrics(true, 'normal')}
                disabled={polling}
                className="flex items-center gap-1.5 px-3 py-2 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-emerald-700 dark:bg-emerald-600/20 dark:hover:bg-emerald-600/30 dark:border-emerald-500/30 dark:text-emerald-300 rounded-lg text-xs font-medium transition"
              >
                <Zap className="w-3.5 h-3.5" /> Sim Normal
              </button>
              <button
                onClick={() => handlePollMetrics(true, 'critical')}
                disabled={polling}
                className="flex items-center gap-1.5 px-3 py-2 bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-700 dark:bg-rose-600/20 dark:hover:bg-rose-600/30 dark:border-rose-500/30 dark:text-rose-300 rounded-lg text-xs font-medium transition"
              >
                <Zap className="w-3.5 h-3.5" /> Sim Critical Alert
              </button>
            </>
          )}
        </div>
      </div>

      {server.last_error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 dark:bg-rose-950/40 dark:border-rose-800/70 text-xs dark:text-rose-200">
          <span className="font-semibold">Last Error:</span> {server.last_error}
        </div>
      )}

      {testResult && (
        <div className={`p-4 rounded-xl border flex items-start gap-3 text-sm ${
          testResult.success
            ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/60 dark:border-emerald-800 dark:text-emerald-200'
            : 'bg-rose-50 border-rose-200 text-rose-800 dark:bg-rose-950/60 dark:border-rose-800 dark:text-rose-200'
        }`}>
          {testResult.success ? (
            <CheckCircle className="w-5 h-5 flex-shrink-0 text-emerald-600 dark:text-emerald-400" />
          ) : (
            <AlertOctagon className="w-5 h-5 flex-shrink-0 text-rose-600 dark:text-rose-400" />
          )}
          <div>
            <p className="font-semibold">{testResult.success ? 'SSH Connection Succeeded' : 'SSH Connection Failed'}</p>
            <p className="text-xs mt-0.5 opacity-90">{testResult.message}</p>
            {testResult.latency_ms !== undefined && (
              <p className="text-xs font-mono mt-1 text-emerald-700 dark:text-emerald-400">Roundtrip Latency: {testResult.latency_ms} ms</p>
            )}
          </div>
        </div>
      )}

      {pollResult && (
        <div className={`p-4 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm ${
          pollResult.success
            ? 'bg-white border-slate-200 text-slate-800 dark:bg-slate-900 dark:border-slate-700 dark:text-slate-200'
            : 'bg-rose-50 border-rose-200 text-rose-800 dark:bg-rose-950/60 dark:border-rose-800 dark:text-rose-200'
        }`}>
          <div>
            <p className="font-semibold">{pollResult.message}</p>
            {pollResult.alerts_triggered > 0 && (
              <p className="text-xs text-amber-600 dark:text-amber-400 mt-1">
                {pollResult.alerts_triggered} threshold breach alert(s) generated!
              </p>
            )}
          </div>
          {pollResult.alerts_triggered > 0 && (
            <Link to="/alerts" className="self-start sm:self-auto px-3 py-1.5 rounded bg-amber-600 text-white text-xs font-medium hover:bg-amber-500 whitespace-nowrap">
              Inspect Alerts →
            </Link>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-600 dark:text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">CPU Utilization</span>
            <Cpu className="w-4 h-4 text-blue-600 dark:text-blue-400" />
          </div>
          <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">{latestMetric?.cpu_usage_percent ?? 0}%</p>
          <p className="text-[11px] text-slate-500 mt-1 font-mono">
            {latestMetric?.cpu_cores ? `${latestMetric.cpu_cores} cores` : 'Cores N/A'} • Load{' '}
            {latestMetric?.load_avg_1m ?? '—'}
          </p>
          <div className="w-full bg-slate-200 dark:bg-slate-800 rounded-full h-1.5 mt-2">
            <div className="bg-blue-500 h-1.5 rounded-full" style={{ width: `${Math.min(latestMetric?.cpu_usage_percent ?? 0, 100)}%` }} />
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-600 dark:text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">RAM Usage</span>
            <Activity className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
          </div>
          <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">{latestMetric?.memory_usage_percent ?? 0}%</p>
          <p className="text-[11px] text-slate-500 mt-1 font-mono">
            {latestMetric ? `${Math.round(latestMetric.memory_used_mb)} / ${Math.round(latestMetric.memory_total_mb)} MB` : '—'}
          </p>
          <div className="w-full bg-slate-200 dark:bg-slate-800 rounded-full h-1.5 mt-2">
            <div className="bg-emerald-500 h-1.5 rounded-full" style={{ width: `${Math.min(latestMetric?.memory_usage_percent ?? 0, 100)}%` }} />
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-600 dark:text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">Storage Disk</span>
            <HardDrive className="w-4 h-4 text-amber-600 dark:text-amber-400" />
          </div>
          <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">{latestMetric?.disk_usage_percent ?? 0}%</p>
          <p className="text-[11px] text-slate-500 mt-1 font-mono">
            {latestMetric ? `${latestMetric.disk_used_gb} / ${latestMetric.disk_total_gb} GB` : '—'}
          </p>
          <div className="w-full bg-slate-200 dark:bg-slate-800 rounded-full h-1.5 mt-2">
            <div className="bg-amber-500 h-1.5 rounded-full" style={{ width: `${Math.min(latestMetric?.disk_usage_percent ?? 0, 100)}%` }} />
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-600 dark:text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">System Uptime</span>
            <Clock className="w-4 h-4 text-purple-600 dark:text-purple-400" />
          </div>
          <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">{formatUptime(latestMetric?.uptime_seconds)}</p>
          <p className="text-[11px] text-slate-500 mt-1 font-mono truncate">
            {latestMetric?.os_name || 'Linux Host'} {latestMetric?.kernel_version ? `• ${latestMetric.kernel_version}` : ''}
          </p>
          <div className="flex items-center gap-2 text-[11px] text-slate-600 dark:text-slate-400 mt-2 font-mono">
            <Network className="w-3.5 h-3.5 text-cyan-600 dark:text-cyan-400" />
            <span>
              RX {formatBytes(latestMetric?.network_rx_bytes || 0)} / TX {formatBytes(latestMetric?.network_tx_bytes || 0)}
            </span>
          </div>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 shadow-sm">
        <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-base mb-1">Host Telemetry History</h3>
        <p className="text-xs text-slate-600 dark:text-slate-400 mb-4">Recent CPU, Memory, and Disk % snapshots for {server.name}</p>
        {chartData.length === 0 ? (
          <div className="h-52 sm:h-56 flex items-center justify-center text-center px-4 text-sm text-slate-500 border border-dashed border-slate-300 dark:border-slate-800 rounded-lg">
            Click &quot;Poll Metrics (SSH)&quot; or &quot;Sim Normal&quot; above to collect telemetry samples.
          </div>
        ) : (
          <div className="h-56 sm:h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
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
                <Area type="monotone" dataKey="cpu" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.2} strokeWidth={2} />
                <Area type="monotone" dataKey="memory" stroke="#10b981" fill="#10b981" fillOpacity={0.2} strokeWidth={2} />
                <Area type="monotone" dataKey="disk" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.15} strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 sm:gap-6">
        <div className="min-w-0 bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 space-y-3 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-sm flex items-center gap-2">
              <Terminal className="w-4 h-4 text-blue-600 dark:text-blue-400 flex-shrink-0" />
              Process Snapshot {latestMetric?.running_processes_count ? `(${latestMetric.running_processes_count} running)` : ''}
            </h3>
            <span className="text-xs text-slate-500">Top CPU consumers</span>
          </div>
          {latestMetric?.top_processes_snapshot ? (
            <pre className="p-3 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-[11px] font-mono text-slate-800 dark:text-slate-300 overflow-x-auto whitespace-pre">
              {latestMetric.top_processes_snapshot}
            </pre>
          ) : (
            <p className="text-xs text-slate-500 py-4">No process snapshot collected yet.</p>
          )}

          <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
            <h4 className="text-xs font-semibold text-slate-700 dark:text-slate-300 mb-2">Recent Host Alerts</h4>
            {serverAlerts.length === 0 ? (
              <p className="text-xs text-slate-500">No alerts recorded for this host.</p>
            ) : (
              <div className="space-y-2">
                {serverAlerts.slice(0, 4).map((a) => (
                  <div key={a.id} className="text-xs p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex items-center justify-between">
                    <span className="text-slate-700 dark:text-slate-300 truncate pr-2">
                      [{a.severity.toUpperCase()}] {a.message}
                    </span>
                    <span className="text-[11px] uppercase font-mono text-slate-500 dark:text-slate-400">{a.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {thresholdForm && (
          <form onSubmit={handleSaveServerThresholds} className="min-w-0 bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 sm:p-5 space-y-4 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-sm flex items-center gap-2">
                <Sliders className="w-4 h-4 text-amber-600 dark:text-amber-400 flex-shrink-0" />
                Host Threshold Override
              </h3>
              <span className="text-[11px] text-slate-600 dark:text-slate-400">
                {thresholdForm.server_id ? 'Custom override active' : 'Inheriting global defaults'}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1">CPU Warn / Crit (%)</label>
                <div className="flex gap-2">
                  <input
                    type="number"
                    disabled={!canConfigThresholds}
                    value={thresholdForm.cpu_warning_percent}
                    onChange={(e) => setThresholdForm({ ...thresholdForm, cpu_warning_percent: parseFloat(e.target.value) || 0 })}
                    className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                  />
                  <input
                    type="number"
                    disabled={!canConfigThresholds}
                    value={thresholdForm.cpu_critical_percent}
                    onChange={(e) => setThresholdForm({ ...thresholdForm, cpu_critical_percent: parseFloat(e.target.value) || 0 })}
                    className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                  />
                </div>
              </div>
              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1">Memory Warn / Crit (%)</label>
                <div className="flex gap-2">
                  <input
                    type="number"
                    disabled={!canConfigThresholds}
                    value={thresholdForm.memory_warning_percent}
                    onChange={(e) => setThresholdForm({ ...thresholdForm, memory_warning_percent: parseFloat(e.target.value) || 0 })}
                    className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                  />
                  <input
                    type="number"
                    disabled={!canConfigThresholds}
                    value={thresholdForm.memory_critical_percent}
                    onChange={(e) => setThresholdForm({ ...thresholdForm, memory_critical_percent: parseFloat(e.target.value) || 0 })}
                    className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                  />
                </div>
              </div>
              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1">Disk Warn / Crit (%)</label>
                <div className="flex gap-2">
                  <input
                    type="number"
                    disabled={!canConfigThresholds}
                    value={thresholdForm.disk_warning_percent}
                    onChange={(e) => setThresholdForm({ ...thresholdForm, disk_warning_percent: parseFloat(e.target.value) || 0 })}
                    className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                  />
                  <input
                    type="number"
                    disabled={!canConfigThresholds}
                    value={thresholdForm.disk_critical_percent}
                    onChange={(e) => setThresholdForm({ ...thresholdForm, disk_critical_percent: parseFloat(e.target.value) || 0 })}
                    className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                  />
                </div>
              </div>
              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1">Cooldown (min)</label>
                <input
                  type="number"
                  min={1}
                  max={1440}
                  disabled={!canConfigThresholds}
                  value={thresholdForm.cooldown_minutes}
                  onChange={(e) => setThresholdForm({ ...thresholdForm, cooldown_minutes: parseInt(e.target.value) || 15 })}
                  className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded text-slate-900 dark:text-slate-100"
                />
              </div>
            </div>

            {thresholdMsg && <p className="text-xs text-emerald-700 dark:text-emerald-300">{thresholdMsg}</p>}

            {canConfigThresholds && (
              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                {thresholdForm.server_id && (
                  <button
                    type="button"
                    onClick={handleResetServerThresholds}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-300 rounded-lg text-xs"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Reset to Global
                  </button>
                )}
                <button
                  type="submit"
                  disabled={savingThresholds}
                  className="flex items-center gap-1.5 px-3.5 py-1.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-xs font-medium"
                >
                  <Save className="w-3.5 h-3.5" /> {savingThresholds ? 'Saving...' : 'Save Host Override'}
                </button>
              </div>
            )}
          </form>
        )}
      </div>
    </div>
  );
};
