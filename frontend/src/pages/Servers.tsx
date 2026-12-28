import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { AuthType, Server } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { Link } from 'react-router-dom';
import { Server as ServerIcon, Plus, RefreshCw, Trash2, Edit3, Activity, Search, X } from 'lucide-react';

export const Servers: React.FC = () => {
  const { hasPermission } = useAuth();
  const [servers, setServers] = useState<Server[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [testingId, setTestingId] = useState<number | null>(null);

  const [editing, setEditing] = useState<Server | null>(null);
  const [editForm, setEditForm] = useState({
    name: '',
    hostname: '',
    ssh_port: 22,
    ssh_username: 'root',
    auth_type: 'ssh_key' as AuthType,
    private_key: '',
    password: '',
    passphrase: '',
    monitoring_interval: 60,
    tags: '',
    is_active: true,
  });
  const [savingEdit, setSavingEdit] = useState(false);

  const canCreate = hasPermission('servers:create');
  const canUpdate = hasPermission('servers:update');
  const canDelete = hasPermission('servers:delete');
  const canTest = hasPermission('servers:test_connection');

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

  useEffect(() => {
    fetchServers();
  }, []);

  const filteredServers = useMemo(() => {
    const q = search.trim().toLowerCase();
    return servers.filter((s) => {
      if (statusFilter !== 'all' && s.status !== statusFilter) return false;
      if (!q) return true;
      return (
        s.name.toLowerCase().includes(q) ||
        s.hostname.toLowerCase().includes(q) ||
        (s.tags || '').toLowerCase().includes(q)
      );
    });
  }, [servers, search, statusFilter]);

  const deleteServer = async (id: number) => {
    if (!window.confirm('Are you sure you want to delete this monitored server?')) return;
    try {
      await api.delete(`/servers/${id}`);
      setServers((prev) => prev.filter((s) => s.id !== id));
      setNotice({ ok: true, text: `Server #${id} deleted.` });
    } catch (err: any) {
      setNotice({ ok: false, text: err.response?.data?.detail || 'Failed to delete server' });
    }
  };

  const quickTestConnection = async (srv: Server) => {
    try {
      setTestingId(srv.id);
      setNotice(null);
      const res = await api.post(`/servers/${srv.id}/test-connection`);
      setNotice({
        ok: Boolean(res.data.success),
        text: `${srv.name}: ${res.data.message}${res.data.latency_ms !== undefined ? ` (${res.data.latency_ms} ms)` : ''}`,
      });
      await fetchServers();
    } catch (err: any) {
      setNotice({ ok: false, text: err.response?.data?.detail || 'SSH connection test failed' });
    } finally {
      setTestingId(null);
    }
  };

  const openEditModal = (srv: Server) => {
    setEditing(srv);
    setEditForm({
      name: srv.name,
      hostname: srv.hostname,
      ssh_port: srv.ssh_port,
      ssh_username: srv.ssh_username,
      auth_type: srv.auth_type,
      private_key: '',
      password: '',
      passphrase: '',
      monitoring_interval: srv.monitoring_interval,
      tags: srv.tags || '',
      is_active: srv.is_active ?? true,
    });
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      setSavingEdit(true);
      const payload: Record<string, any> = {
        name: editForm.name,
        hostname: editForm.hostname,
        ssh_port: editForm.ssh_port,
        ssh_username: editForm.ssh_username,
        auth_type: editForm.auth_type,
        monitoring_interval: editForm.monitoring_interval,
        tags: editForm.tags,
        is_active: editForm.is_active,
      };
      if (editForm.auth_type === 'ssh_key' && editForm.private_key.trim()) {
        payload.private_key = editForm.private_key;
      }
      if (editForm.auth_type === 'password' && editForm.password) {
        payload.password = editForm.password;
      }
      if (editForm.passphrase) {
        payload.passphrase = editForm.passphrase;
      }

      await api.put(`/servers/${editing.id}`, payload);
      setEditing(null);
      setNotice({ ok: true, text: `Updated server '${editForm.name}'.` });
      await fetchServers();
    } catch (err: any) {
      setNotice({ ok: false, text: err.response?.data?.detail || 'Failed to update server' });
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100">Server Fleet Inventory</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">Register, manage and configure monitored remote Linux endpoints</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          <button
            onClick={fetchServers}
            className="flex items-center gap-2 px-3.5 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-300 dark:border-slate-700 rounded-lg text-sm font-medium transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          {canCreate && (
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

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 dark:text-slate-500 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Filter by server name, hostname, or tag..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-200 placeholder-slate-400 dark:placeholder-slate-500 focus:outline-none focus:border-blue-500"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-200"
        >
          <option value="all">All Statuses</option>
          <option value="online">Online</option>
          <option value="warning">Warning</option>
          <option value="critical">Critical</option>
          <option value="offline">Offline</option>
          <option value="unknown">Unknown</option>
        </select>
      </div>

      {notice && (
        <div
          className={`p-3.5 rounded-xl border text-xs flex items-center justify-between ${
            notice.ok
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/50 dark:border-emerald-800 dark:text-emerald-200'
              : 'bg-rose-50 border-rose-200 text-rose-800 dark:bg-rose-950/50 dark:border-rose-800 dark:text-rose-200'
          }`}
        >
          <span>{notice.text}</span>
          <button onClick={() => setNotice(null)} className="text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white ml-4">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-700 dark:text-slate-300 whitespace-nowrap">
            <thead className="bg-slate-100/80 dark:bg-slate-950/50 text-xs uppercase font-medium text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 sm:px-6 py-3">Server Name</th>
                <th className="px-4 sm:px-6 py-3">Hostname / IP</th>
                <th className="px-4 sm:px-6 py-3">SSH Port</th>
                <th className="px-4 sm:px-6 py-3">SSH User</th>
                <th className="px-4 sm:px-6 py-3">Auth Mode</th>
                <th className="px-4 sm:px-6 py-3">Status</th>
                <th className="px-4 sm:px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filteredServers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 sm:px-6 py-10 text-center text-slate-500 whitespace-normal">
                    {servers.length === 0
                      ? 'No remote servers configured. Click "Add Server" to begin.'
                      : 'No servers match your filter criteria.'}
                  </td>
                </tr>
              ) : (
                filteredServers.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition">
                    <td className="px-4 sm:px-6 py-4 font-medium text-slate-900 dark:text-slate-100">
                      <div className="flex items-center gap-2">
                        <ServerIcon className="w-4 h-4 text-blue-600 dark:text-blue-400 flex-shrink-0" />
                        <Link to={`/servers/${s.id}`} className="hover:underline">
                          {s.name}
                        </Link>
                        {s.is_active === false && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                            PAUSED
                          </span>
                        )}
                      </div>
                      {s.tags && <p className="text-[11px] text-slate-500 mt-0.5">{s.tags}</p>}
                    </td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs text-slate-700 dark:text-slate-300">{s.hostname}</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{s.ssh_port}</td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs">{s.ssh_username}</td>
                    <td className="px-4 sm:px-6 py-4 text-xs uppercase font-mono">{s.auth_type}</td>
                    <td className="px-4 sm:px-6 py-4">
                      <StatusBadge status={s.status} />
                    </td>
                    <td className="px-4 sm:px-6 py-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <Link
                          to={`/servers/${s.id}`}
                          className="text-xs font-medium text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300 px-2 py-1"
                        >
                          Details
                        </Link>
                        {canTest && (
                          <button
                            onClick={() => quickTestConnection(s)}
                            disabled={testingId === s.id}
                            className="text-slate-500 dark:text-slate-400 hover:text-emerald-600 dark:hover:text-emerald-400 p-1"
                            title="Test SSH Connection"
                          >
                            <Activity className={`w-4 h-4 ${testingId === s.id ? 'animate-spin' : ''}`} />
                          </button>
                        )}
                        {canUpdate && (
                          <button
                            onClick={() => openEditModal(s)}
                            className="text-slate-500 dark:text-slate-400 hover:text-amber-600 dark:hover:text-amber-400 p-1"
                            title="Edit Server"
                          >
                            <Edit3 className="w-4 h-4" />
                          </button>
                        )}
                        {canDelete && (
                          <button
                            onClick={() => deleteServer(s.id)}
                            className="text-slate-500 hover:text-rose-600 dark:hover:text-rose-400 p-1"
                            title="Delete"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {editing && (
        <div className="fixed inset-0 bg-slate-900/50 dark:bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-3 sm:p-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-2xl max-w-xl w-full p-4 sm:p-6 space-y-4 max-h-[90dvh] overflow-y-auto shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">Edit Server: {editing.name}</h3>
              <button onClick={() => setEditing(null)} className="text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleSaveEdit} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">Server Name</label>
                  <input
                    type="text"
                    required
                    value={editForm.name}
                    onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">Hostname / IP</label>
                  <input
                    type="text"
                    required
                    value={editForm.hostname}
                    onChange={(e) => setEditForm({ ...editForm, hostname: e.target.value })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">SSH Port</label>
                  <input
                    type="number"
                    required
                    min={1}
                    max={65535}
                    value={editForm.ssh_port}
                    onChange={(e) => setEditForm({ ...editForm, ssh_port: parseInt(e.target.value) || 22 })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">SSH Username</label>
                  <input
                    type="text"
                    required
                    value={editForm.ssh_username}
                    onChange={(e) => setEditForm({ ...editForm, ssh_username: e.target.value })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">Auth Method</label>
                  <select
                    value={editForm.auth_type}
                    onChange={(e) => setEditForm({ ...editForm, auth_type: e.target.value as AuthType })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  >
                    <option value="ssh_key">SSH Key</option>
                    <option value="password">Password</option>
                  </select>
                </div>
              </div>

              {editForm.auth_type === 'ssh_key' ? (
                <div className="space-y-2">
                  <label className="block text-xs text-slate-600 dark:text-slate-400">Replace Private Key (leave blank to keep existing)</label>
                  <textarea
                    rows={3}
                    value={editForm.private_key}
                    onChange={(e) => setEditForm({ ...editForm, private_key: e.target.value })}
                    className="w-full font-mono text-xs px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100"
                  />
                  <input
                    type="password"
                    placeholder="New Passphrase (optional)"
                    value={editForm.passphrase}
                    onChange={(e) => setEditForm({ ...editForm, passphrase: e.target.value })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
              ) : (
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">Replace SSH Password (leave blank to keep existing)</label>
                  <input
                    type="password"
                    value={editForm.password}
                    onChange={(e) => setEditForm({ ...editForm, password: e.target.value })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">Poll Interval (s)</label>
                  <input
                    type="number"
                    min={10}
                    max={3600}
                    value={editForm.monitoring_interval}
                    onChange={(e) => setEditForm({ ...editForm, monitoring_interval: parseInt(e.target.value) || 60 })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-600 dark:text-slate-400 mb-1">Tags</label>
                  <input
                    type="text"
                    value={editForm.tags}
                    onChange={(e) => setEditForm({ ...editForm, tags: e.target.value })}
                    className="w-full px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={editForm.is_active}
                  onChange={(e) => setEditForm({ ...editForm, is_active: e.target.checked })}
                  className="rounded border-slate-300 bg-white dark:border-slate-700 dark:bg-slate-950"
                />
                Enable automated background monitoring for this server
              </label>

              <div className="flex justify-end gap-3 pt-3 border-t border-slate-200 dark:border-slate-800">
                <button
                  type="button"
                  onClick={() => setEditing(null)}
                  className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-300 rounded-lg text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingEdit}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-sm font-medium"
                >
                  {savingEdit ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
