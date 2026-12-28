import React, { useCallback, useEffect, useState } from 'react';
import { api, extractApiError } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { AuditLog, User } from '../types';
import { Shield, UserPlus, Trash2, ScrollText, RefreshCw } from 'lucide-react';

export const Users: React.FC = () => {
  const { user: currentUser, hasPermission } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    username: '',
    email: '',
    full_name: '',
    password: '',
    role_name: 'operator',
  });

  const canCreate = hasPermission('users:create');
  const canUpdate = hasPermission('users:update');
  const canDelete = hasPermission('users:delete');
  const canReadAudit = hasPermission('audit_logs:read');

  const loadUsers = useCallback(async () => {
    try {
      setError(null);
      const res = await api.get<User[]>('/users');
      setUsers(res.data);
    } catch {
      try {
        const me = await api.get<User>('/auth/me');
        setUsers([me.data]);
      } catch (err) {
        setError(extractApiError(err, 'Failed to load user profile'));
      }
    }
  }, []);

  const loadAuditLogs = useCallback(async () => {
    if (!canReadAudit) return;
    try {
      const res = await api.get<AuditLog[]>('/audit-logs?limit=25');
      setAuditLogs(res.data);
    } catch {
      // Non-admin roles cannot access audit logs
    }
  }, [canReadAudit]);

  useEffect(() => {
    loadUsers();
    loadAuditLogs();
  }, [loadUsers, loadAuditLogs]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setError(null);
      await api.post('/users', form);
      setForm({ username: '', email: '', full_name: '', password: '', role_name: 'operator' });
      setShowForm(false);
      await loadUsers();
      await loadAuditLogs();
    } catch (err: any) {
      setError(extractApiError(err, 'Failed to create user'));
    }
  };

  const handleUpdateUser = async (target: User, patch: { role_name?: string; is_active?: boolean }) => {
    try {
      setError(null);
      await api.put(`/users/${target.id}`, patch);
      await loadUsers();
      await loadAuditLogs();
    } catch (err: any) {
      setError(extractApiError(err, 'Failed to update user'));
    }
  };

  const handleDeleteUser = async (target: User) => {
    if (!window.confirm(`Delete user '${target.username}'?`)) return;
    try {
      setError(null);
      await api.delete(`/users/${target.id}`);
      await loadUsers();
      await loadAuditLogs();
    } catch (err: any) {
      setError(extractApiError(err, 'Failed to delete user'));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100">User & Access Management</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">Manage role-based access control accounts and review security audit logs</p>
        </div>
        {canCreate && (
          <button
            onClick={() => setShowForm((v) => !v)}
            className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition"
          >
            <UserPlus className="w-4 h-4" /> {showForm ? 'Close Form' : 'Add User'}
          </button>
        )}
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 dark:bg-rose-950/60 dark:border-rose-800 dark:text-rose-300 text-xs">{error}</div>
      )}

      {showForm && canCreate && (
        <form onSubmit={handleCreateUser} className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-5 grid grid-cols-1 sm:grid-cols-2 gap-4 shadow-sm">
          <input
            type="text"
            required
            placeholder="Username"
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            className="px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
          />
          <input
            type="email"
            required
            placeholder="Email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
          />
          <input
            type="text"
            placeholder="Full Name"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            className="px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
          />
          <input
            type="password"
            required
            minLength={8}
            maxLength={72}
            placeholder="Password (min 8 chars)"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
          />
          <select
            value={form.role_name}
            onChange={(e) => setForm({ ...form, role_name: e.target.value })}
            className="px-3 py-2 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-800 rounded-lg text-sm text-slate-900 dark:text-slate-100"
          >
            <option value="viewer">Viewer</option>
            <option value="operator">Operator</option>
            <option value="admin">Admin</option>
          </select>
          <button type="submit" className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium">
            Create User
          </button>
        </form>
      )}

      <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="p-4 sm:p-5 border-b border-slate-200 dark:border-slate-800 flex items-center gap-3">
          <Shield className="w-5 h-5 text-blue-600 dark:text-blue-400 flex-shrink-0" />
          <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-sm">System Users & Security Principals</h3>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-700 dark:text-slate-300 whitespace-nowrap">
            <thead className="bg-slate-100/80 dark:bg-slate-950/50 text-xs uppercase font-medium text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 sm:px-6 py-3">Username</th>
                <th className="px-4 sm:px-6 py-3">Email</th>
                <th className="px-4 sm:px-6 py-3">Role</th>
                <th className="px-4 sm:px-6 py-3">Status</th>
                { (canUpdate || canDelete) && <th className="px-4 sm:px-6 py-3 text-right">Actions</th> }
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {users.map((u) => {
                const isSelf = currentUser?.id === u.id;
                const roleName = u.role?.name || 'viewer';
                return (
                  <tr key={u.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition">
                    <td className="px-4 sm:px-6 py-4 font-medium text-slate-900 dark:text-slate-100">
                      {u.username}
                      {isSelf && <span className="ml-2 text-[10px] text-blue-600 dark:text-blue-400">(You)</span>}
                    </td>
                    <td className="px-4 sm:px-6 py-4 font-mono text-xs text-slate-600 dark:text-slate-400">{u.email}</td>
                    <td className="px-4 sm:px-6 py-4 text-xs">
                      {canUpdate && !isSelf && roleName !== 'super_admin' ? (
                        <select
                          value={roleName}
                          onChange={(e) => handleUpdateUser(u, { role_name: e.target.value })}
                          className="px-2 py-1 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded text-xs text-slate-900 dark:text-slate-200 uppercase font-semibold"
                        >
                          <option value="viewer">viewer</option>
                          <option value="operator">operator</option>
                          <option value="admin">admin</option>
                        </select>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200 dark:bg-blue-950 dark:text-blue-400 dark:border-blue-800 uppercase font-semibold">
                          {roleName}
                        </span>
                      )}
                    </td>
                    <td className="px-4 sm:px-6 py-4 text-xs">
                      {canUpdate && !isSelf && roleName !== 'super_admin' ? (
                        <button
                          onClick={() => handleUpdateUser(u, { is_active: !u.is_active })}
                          className={`px-2 py-0.5 rounded border text-xs ${
                            u.is_active
                              ? 'bg-emerald-50 border-emerald-200 text-emerald-700 dark:bg-emerald-950/60 dark:border-emerald-800 dark:text-emerald-400'
                              : 'bg-rose-50 border-rose-200 text-rose-700 dark:bg-rose-950/60 dark:border-rose-800 dark:text-rose-400'
                          }`}
                        >
                          {u.is_active ? 'Active' : 'Disabled'}
                        </button>
                      ) : (
                        <span className={u.is_active ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}>
                          {u.is_active ? 'Active' : 'Disabled'}
                        </span>
                      )}
                    </td>
                    {(canUpdate || canDelete) && (
                      <td className="px-4 sm:px-6 py-4 text-right">
                        {canDelete && !isSelf && roleName !== 'super_admin' && (
                          <button
                            onClick={() => handleDeleteUser(u)}
                            className="text-slate-500 hover:text-rose-600 dark:hover:text-rose-400 p-1"
                            title="Delete user"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {canReadAudit && (
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
          <div className="p-4 sm:p-5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-3">
              <ScrollText className="w-5 h-5 text-emerald-600 dark:text-emerald-400 flex-shrink-0" />
              <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-sm">Recent Security Audit Trail</h3>
            </div>
            <button
              onClick={loadAuditLogs}
              className="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200 whitespace-nowrap"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-700 dark:text-slate-300 whitespace-nowrap">
              <thead className="bg-slate-100/80 dark:bg-slate-950/50 uppercase font-medium text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="px-4 sm:px-6 py-3">Timestamp</th>
                  <th className="px-4 sm:px-6 py-3">Action</th>
                  <th className="px-4 sm:px-6 py-3">Resource</th>
                  <th className="px-4 sm:px-6 py-3">Source IP</th>
                  <th className="px-4 sm:px-6 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {auditLogs.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 sm:px-6 py-6 text-center text-slate-500 whitespace-normal">
                      No audit events logged yet.
                    </td>
                  </tr>
                ) : (
                  auditLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="px-4 sm:px-6 py-3 text-slate-600 dark:text-slate-400 whitespace-nowrap">
                        {new Date(log.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 sm:px-6 py-3 font-mono text-blue-700 dark:text-blue-300">{log.action}</td>
                      <td className="px-4 sm:px-6 py-3 font-mono text-slate-600 dark:text-slate-400">
                        {log.resource_type}
                        {log.resource_id ? `#${log.resource_id}` : ''}
                      </td>
                      <td className="px-4 sm:px-6 py-3 font-mono text-slate-600 dark:text-slate-400">{log.ip_address || '—'}</td>
                      <td className="px-4 sm:px-6 py-3 text-slate-700 dark:text-slate-300 max-w-md truncate" title={log.details || ''}>
                        {log.details || '—'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
