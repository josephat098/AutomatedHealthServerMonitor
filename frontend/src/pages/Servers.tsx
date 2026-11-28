import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Server } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { Link } from 'react-router-dom';
import { Server as ServerIcon, Plus, RefreshCw, Trash2, ShieldAlert } from 'lucide-react';

export const Servers: React.FC = () => {
  const [servers, setServers] = useState<Server[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchServers = async () => {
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

  const deleteServer = async (id: number) => {
    if (!window.confirm('Are you sure you want to delete this monitored server?')) return;
    try {
      await api.delete(`/servers/${id}`);
      setServers((prev) => prev.filter((s) => s.id !== id));
    } catch (err) {
      alert('Failed to delete server');
    }
  };

  useEffect(() => {
    fetchServers();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Server Fleet Inventory</h2>
          <p className="text-sm text-slate-400">Register, manage and configure monitored remote Linux endpoints</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchServers}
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

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-300">
            <thead className="bg-slate-950/50 text-xs uppercase font-medium text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-6 py-3">Server Name</th>
                <th className="px-6 py-3">Hostname / IP</th>
                <th className="px-6 py-3">SSH Port</th>
                <th className="px-6 py-3">SSH User</th>
                <th className="px-6 py-3">Auth Mode</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {servers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-10 text-center text-slate-500">
                    No remote servers configured. Click &quot;Add Server&quot; to begin.
                  </td>
                </tr>
              ) : (
                servers.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-800/40 transition">
                    <td className="px-6 py-4 font-medium text-slate-100 flex items-center gap-2">
                      <ServerIcon className="w-4 h-4 text-blue-400" />
                      <Link to={`/servers/${s.id}`} className="hover:underline">
                        {s.name}
                      </Link>
                    </td>
                    <td className="px-6 py-4 font-mono text-xs text-slate-300">{s.hostname}</td>
                    <td className="px-6 py-4 font-mono text-xs">{s.ssh_port}</td>
                    <td className="px-6 py-4 font-mono text-xs">{s.ssh_username}</td>
                    <td className="px-6 py-4 text-xs uppercase font-mono">{s.auth_type}</td>
                    <td className="px-6 py-4">
                      <StatusBadge status={s.status} />
                    </td>
                    <td className="px-6 py-4 text-right flex items-center justify-end gap-3">
                      <Link
                        to={`/servers/${s.id}`}
                        className="text-xs font-medium text-blue-400 hover:text-blue-300"
                      >
                        Details
                      </Link>
                      <button
                        onClick={() => deleteServer(s.id)}
                        className="text-slate-500 hover:text-rose-400 p-1"
                        title="Delete"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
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
