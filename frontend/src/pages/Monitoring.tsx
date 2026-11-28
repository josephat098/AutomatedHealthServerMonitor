import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Server } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { Activity, RefreshCw } from 'lucide-react';

export const Monitoring: React.FC = () => {
  const [servers, setServers] = useState<Server[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchLiveTelemetry = async () => {
    try {
      setLoading(true);
      const res = await api.get<Server[]>('/servers');
      setServers(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLiveTelemetry();
    const interval = setInterval(fetchLiveTelemetry, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Live Resource Telemetry</h2>
          <p className="text-sm text-slate-400">High-frequency real-time stream of CPU, memory, disk and processes</p>
        </div>
        <button
          onClick={fetchLiveTelemetry}
          className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Stream
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {servers.map((s) => (
          <div key={s.id} className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-200">{s.name}</span>
              <StatusBadge status={s.status} />
            </div>
            <p className="font-mono text-xs text-slate-500">{s.hostname}:{s.ssh_port}</p>

            <div className="space-y-2 pt-2 border-t border-slate-800">
              <div className="flex justify-between text-xs text-slate-400">
                <span>Polling Frequency</span>
                <span className="font-mono text-slate-200">{s.monitoring_interval}s</span>
              </div>
              <div className="flex justify-between text-xs text-slate-400">
                <span>Last Polled</span>
                <span className="font-mono text-slate-200">
                  {s.last_check_at ? new Date(s.last_check_at).toLocaleTimeString() : 'Pending'}
                </span>
              </div>
            </div>
          </div>
        ))}
        {servers.length === 0 && (
          <div className="col-span-full py-12 text-center text-slate-500 bg-slate-900/40 border border-slate-800 rounded-xl">
            No active servers to monitor.
          </div>
        )}
      </div>
    </div>
  );
};
