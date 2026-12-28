import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { AlertThreshold } from '../types';
import { Bell, CheckCircle2, KeyRound, Save } from 'lucide-react';

export const Settings: React.FC = () => {
  const { hasPermission, logout } = useAuth();
  const canConfigure = hasPermission('thresholds:configure');

  const [form, setForm] = useState<AlertThreshold>({
    server_id: null,
    cpu_warning_percent: 75,
    cpu_critical_percent: 90,
    memory_warning_percent: 80,
    memory_critical_percent: 95,
    disk_warning_percent: 80,
    disk_critical_percent: 90,
    cooldown_minutes: 15,
    is_enabled: true,
  });
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });
  const [pwSaving, setPwSaving] = useState(false);
  const [pwMsg, setPwMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    api
      .get<AlertThreshold>('/alerts/thresholds')
      .then((res) => setForm(res.data))
      .catch(console.error);
  }, []);

  const handleSave = async () => {
    try {
      setSaving(true);
      setSavedMsg(null);
      await api.post('/alerts/thresholds', form);
      setSavedMsg({ ok: true, text: 'Global threshold settings persisted to database.' });
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      const text = Array.isArray(detail) ? detail.map((d: any) => d.msg).join('; ') : detail || 'Failed to save settings';
      setSavedMsg({ ok: false, text });
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setPwSaving(true);
      setPwMsg(null);
      const res = await api.post('/auth/change-password', pwForm);
      setPwMsg({ ok: true, text: res.data.message || 'Password updated.' });
      setPwForm({ current_password: '', new_password: '' });
      setTimeout(() => logout(), 1500);
    } catch (err: any) {
      setPwMsg({ ok: false, text: err.response?.data?.detail || 'Failed to change password' });
    } finally {
      setPwSaving(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h2 className="text-lg sm:text-xl font-bold text-slate-100">Global System Settings</h2>
        <p className="text-sm text-slate-400">Configure global alert thresholds and personal account security</p>
      </div>

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 sm:p-6 space-y-6">
        <div>
          <h3 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
            <Bell className="w-4 h-4 text-blue-400" /> Default Resource Thresholds (%)
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">CPU Warning Level (%)</label>
              <input
                type="number"
                disabled={!canConfigure}
                value={form.cpu_warning_percent}
                onChange={(e) => setForm({ ...form, cpu_warning_percent: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">CPU Critical Level (%)</label>
              <input
                type="number"
                disabled={!canConfigure}
                value={form.cpu_critical_percent}
                onChange={(e) => setForm({ ...form, cpu_critical_percent: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">RAM Warning Level (%)</label>
              <input
                type="number"
                disabled={!canConfigure}
                value={form.memory_warning_percent}
                onChange={(e) => setForm({ ...form, memory_warning_percent: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">RAM Critical Level (%)</label>
              <input
                type="number"
                disabled={!canConfigure}
                value={form.memory_critical_percent}
                onChange={(e) => setForm({ ...form, memory_critical_percent: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Disk Warning Level (%)</label>
              <input
                type="number"
                disabled={!canConfigure}
                value={form.disk_warning_percent}
                onChange={(e) => setForm({ ...form, disk_warning_percent: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Disk Critical Level (%)</label>
              <input
                type="number"
                disabled={!canConfigure}
                value={form.disk_critical_percent}
                onChange={(e) => setForm({ ...form, disk_critical_percent: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Notification Cooldown (minutes)</label>
              <input
                type="number"
                min={1}
                max={1440}
                disabled={!canConfigure}
                value={form.cooldown_minutes}
                onChange={(e) => setForm({ ...form, cooldown_minutes: parseInt(e.target.value) || 15 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>

            <div className="flex items-end pb-2">
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  disabled={!canConfigure}
                  checked={form.is_enabled}
                  onChange={(e) => setForm({ ...form, is_enabled: e.target.checked })}
                  className="rounded border-slate-700 bg-slate-950"
                />
                Enable Automated Alert Evaluation
              </label>
            </div>
          </div>
        </div>

        {savedMsg && (
          <div
            className={`p-3 bg-slate-950 border rounded-lg text-xs flex items-center gap-2 ${
              savedMsg.ok ? 'border-emerald-800 text-emerald-300' : 'border-rose-800 text-rose-300'
            }`}
          >
            <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
            {savedMsg.text}
          </div>
        )}

        {canConfigure && (
          <div className="pt-4 border-t border-slate-800 flex justify-end">
            <button
              onClick={handleSave}
              disabled={saving}
              className="flex items-center gap-2 px-5 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition"
            >
              <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Thresholds'}
            </button>
          </div>
        )}
      </div>

      <form onSubmit={handleChangePassword} className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 sm:p-6 space-y-4">
        <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-amber-400" /> Change Account Password
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">Current Password</label>
            <input
              type="password"
              required
              value={pwForm.current_password}
              onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
              className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">New Password (min 8 chars)</label>
            <input
              type="password"
              required
              minLength={8}
              maxLength={72}
              value={pwForm.new_password}
              onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
              className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
            />
          </div>
        </div>
        {pwMsg && (
          <p className={`text-xs ${pwMsg.ok ? 'text-emerald-300' : 'text-rose-300'}`}>{pwMsg.text}</p>
        )}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={pwSaving}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-lg text-sm font-medium transition"
          >
            {pwSaving ? 'Updating...' : 'Update Password'}
          </button>
        </div>
      </form>
    </div>
  );
};
