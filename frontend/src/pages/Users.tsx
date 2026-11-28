import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { User } from '../types';
import { Users as UsersIcon, Shield, UserPlus } from 'lucide-react';

export const Users: React.FC = () => {
  const [currentUser, setCurrentUser] = useState<User | null>(null);

  useEffect(() => {
    api.get<User>('/auth/me').then((res) => setCurrentUser(res.data)).catch(console.error);
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">User & Access Management</h2>
          <p className="text-sm text-slate-400">Configure role-based access control, operator privileges and security audits</p>
        </div>
      </div>

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden">
        <div className="p-5 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Shield className="w-5 h-5 text-blue-400" />
            <h3 className="font-semibold text-slate-100 text-sm">System Users & Security Principals</h3>
          </div>
        </div>

        <table className="w-full text-left text-sm text-slate-300">
          <thead className="bg-slate-950/50 text-xs uppercase font-medium text-slate-400 border-b border-slate-800">
            <tr>
              <th className="px-6 py-3">Username</th>
              <th className="px-6 py-3">Email</th>
              <th className="px-6 py-3">Role</th>
              <th className="px-6 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            <tr className="hover:bg-slate-800/40 transition">
              <td className="px-6 py-4 font-medium text-slate-100">{currentUser?.username || 'superadmin'}</td>
              <td className="px-6 py-4 font-mono text-xs text-slate-400">{currentUser?.email || 'admin@servermonitor.local'}</td>
              <td className="px-6 py-4 text-xs">
                <span className="px-2 py-0.5 rounded bg-blue-950 text-blue-400 border border-blue-800 uppercase font-semibold">
                  Super Administrator
                </span>
              </td>
              <td className="px-6 py-4 text-xs text-emerald-400">Active</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
};
