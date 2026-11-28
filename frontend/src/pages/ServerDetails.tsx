import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import { Server, ServerMetric } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { ArrowLeft, Cpu, HardDrive, Wifi, Clock, Activity, CheckCircle, AlertOctagon } from 'lucide-react';

export const ServerDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [server, setServer] = useState<Server | null>(null);
  const [latestMetric, setLatestMetric] = useState<ServerMetric | null>(null);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<any | null>(null);

  const fetchServerDetails = async () => {
    try {
      const serverRes = await api.get<Server>(`/servers/${id}`);
      setServer(serverRes.data);
      try {
        const metricRes = await api.get<ServerMetric>(`/monitoring/${id}`);
        setLatestMetric(metricRes.data);
      } catch {
        // No metrics recorded yet
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleTestConnection = async () => {
    try {
      setTesting(true);
      setTestResult(null);
      const res = await api.post(`/servers/${id}/test-connection`);
      setTestResult(res.data);
    } catch (err: any) {
      setTestResult({
        success: false,
        message: err.response?.data?.detail || err.message || 'Connection test failed',
      });
    } finally {
      setTesting(false);
    }
  };

  useEffect(() => {
    fetchServerDetails();
  }, [id]);

  if (!server) {
    return <div className="text-slate-400 text-sm">Loading server details...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to="/servers" className="p-2 bg-slate-900 border border-slate-800 rounded-lg text-slate-400 hover:text-white transition">
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-xl font-bold text-slate-100">{server.name}</h2>
              <StatusBadge status={server.status} />
            </div>
            <p className="text-xs text-slate-400 font-mono mt-0.5">
              {server.ssh_username}@{server.hostname}:{server.ssh_port}
            </p>
          </div>
        </div>

        <button
          onClick={handleTestConnection}
          disabled={testing}
          className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 rounded-lg text-sm font-medium transition"
        >
          <Activity className={`w-4 h-4 ${testing ? 'animate-spin' : ''}`} />
          {testing ? 'Testing SSH...' : 'Test SSH Connection'}
        </button>
      </div>

      {testResult && (
        <div className={`p-4 rounded-xl border flex items-start gap-3 text-sm ${
          testResult.success
            ? 'bg-emerald-950/60 border-emerald-800 text-emerald-200'
            : 'bg-rose-950/60 border-rose-800 text-rose-200'
        }`}>
          {testResult.success ? (
            <CheckCircle className="w-5 h-5 flex-shrink-0 text-emerald-400" />
          ) : (
            <AlertOctagon className="w-5 h-5 flex-shrink-0 text-rose-400" />
          )}
          <div>
            <p className="font-semibold">{testResult.success ? 'SSH Connection Succeeded' : 'SSH Connection Failed'}</p>
            <p className="text-xs mt-0.5 opacity-90">{testResult.message}</p>
            {testResult.latency_ms && (
              <p className="text-xs font-mono mt-1 text-emerald-400">Roundtrip Latency: {testResult.latency_ms} ms</p>
            )}
          </div>
        </div>
      )}

      {/* Metrics Summary Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">CPU Utilization</span>
            <Cpu className="w-4 h-4 text-blue-400" />
          </div>
          <p className="text-2xl font-bold text-slate-100">{latestMetric?.cpu_usage_percent ?? 0}%</p>
          <div className="w-full bg-slate-800 rounded-full h-1.5 mt-3">
            <div
              className="bg-blue-500 h-1.5 rounded-full"
              style={{ width: `${Math.min(latestMetric?.cpu_usage_percent ?? 0, 100)}%` }}
            />
          </div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">RAM Usage</span>
            <Activity className="w-4 h-4 text-emerald-400" />
          </div>
          <p className="text-2xl font-bold text-slate-100">{latestMetric?.memory_usage_percent ?? 0}%</p>
          <div className="w-full bg-slate-800 rounded-full h-1.5 mt-3">
            <div
              className="bg-emerald-500 h-1.5 rounded-full"
              style={{ width: `${Math.min(latestMetric?.memory_usage_percent ?? 0, 100)}%` }}
            />
          </div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">Storage Disk</span>
            <HardDrive className="w-4 h-4 text-amber-400" />
          </div>
          <p className="text-2xl font-bold text-slate-100">{latestMetric?.disk_usage_percent ?? 0}%</p>
          <div className="w-full bg-slate-800 rounded-full h-1.5 mt-3">
            <div
              className="bg-amber-500 h-1.5 rounded-full"
              style={{ width: `${Math.min(latestMetric?.disk_usage_percent ?? 0, 100)}%` }}
            />
          </div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium uppercase tracking-wider">System Uptime</span>
            <Clock className="w-4 h-4 text-purple-400" />
          </div>
          <p className="text-2xl font-bold text-slate-100">
            {latestMetric?.uptime_seconds ? `${Math.floor(latestMetric.uptime_seconds / 86400)}d ${Math.floor((latestMetric.uptime_seconds % 86400) / 3600)}h` : 'Unknown'}
          </p>
          <p className="text-xs text-slate-500 mt-2 font-mono">Continuous Availability</p>
        </div>
      </div>
    </div>
  );
};
