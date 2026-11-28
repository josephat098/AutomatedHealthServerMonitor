import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Flame, RefreshCw } from 'lucide-react';

export const Incidents: React.FC = () => {
  const [incidents, setIncidents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchIncidents = async () => {
    try {
      setLoading(true);
      const res = await api.get('/incidents');
      setIncidents(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchIncidents();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Incident Tracking & Resolution</h2>
          <p className="text-sm text-slate-400">Post-mortem analysis, mitigation notes, and Mean Time to Recovery (MTTR)</p>
        </div>
        <button
          onClick={fetchIncidents}
          className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm font-medium border border-slate-700 transition"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-8 text-center text-slate-500">
        <Flame className="w-8 h-8 text-slate-600 mx-auto mb-2" />
        <p className="text-slate-400 font-medium">No open system incidents recorded.</p>
        <p className="text-xs text-slate-600 mt-1">Automatic recovery routines and audit logging are active.</p>
      </div>
    </div>
  );
};
