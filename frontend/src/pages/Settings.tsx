import React, { useState } from 'react';
import { Settings as SettingsIcon, Save, Key, Shield, Bell } from 'lucide-react';

export const Settings: React.FC = () => {
  const [settings, setSettings] = useState({
    cpu_warning: 75,
    cpu_critical: 90,
    memory_warning: 80,
    memory_critical: 95,
    disk_warning: 80,
    disk_critical: 90,
    cooldown_minutes: 15,
  });

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Global System Settings</h2>
        <p className="text-sm text-slate-400">Configure global monitoring defaults, alert thresholds, and security policies</p>
      </div>

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-6 space-y-6">
        <div>
          <h3 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
            <Bell className="w-4 h-4 text-blue-400" /> Default Resource Thresholds (%)
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">CPU Warning Level (%)</label>
              <input
                type="number"
                value={settings.cpu_warning}
                onChange={(e) => setSettings({ ...settings, cpu_warning: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">CPU Critical Level (%)</label>
              <input
                type="number"
                value={settings.cpu_critical}
                onChange={(e) => setSettings({ ...settings, cpu_critical: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">RAM Warning Level (%)</label>
              <input
                type="number"
                value={settings.memory_warning}
                onChange={(e) => setSettings({ ...settings, memory_warning: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">RAM Critical Level (%)</label>
              <input
                type="number"
                value={settings.memory_critical}
                onChange={(e) => setSettings({ ...settings, memory_critical: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100"
              />
            </div>
          </div>
        </div>

        <div className="pt-4 border-t border-slate-800 flex justify-end">
          <button
            onClick={() => alert('Global threshold settings updated successfully')}
            className="flex items-center gap-2 px-5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition"
          >
            <Save className="w-4 h-4" /> Save Thresholds
          </button>
        </div>
      </div>
    </div>
  );
};
