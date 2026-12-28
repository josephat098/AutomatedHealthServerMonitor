import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { Incident, IncidentStatus } from '../types';
import { CheckCircle2, Flame, MessageSquarePlus, RefreshCw, ChevronDown, ChevronUp } from 'lucide-react';

export const Incidents: React.FC = () => {
  const { hasPermission } = useAuth();
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [noteDrafts, setNoteDrafts] = useState<Record<number, string>>({});
  const [resolutionDrafts, setResolutionDrafts] = useState<Record<number, string>>({});
  const canManage = hasPermission('incidents:manage');

  const fetchIncidents = useCallback(async () => {
    try {
      setLoading(true);
      const url = statusFilter === 'all' ? '/incidents' : `/incidents?status=${statusFilter}`;
      const res = await api.get<Incident[]>(url);
      setIncidents(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  const updateStatus = async (id: number, status: IncidentStatus) => {
    try {
      await api.put(`/incidents/${id}/status`, { status });
      await fetchIncidents();
    } catch {
      alert('Failed to update incident status');
    }
  };

  const addNote = async (id: number) => {
    const text = (noteDrafts[id] || '').trim();
    if (!text) return;
    try {
      await api.post(`/incidents/${id}/notes`, { note: text });
      setNoteDrafts((prev) => ({ ...prev, [id]: '' }));
      await fetchIncidents();
    } catch {
      alert('Failed to add investigation note');
    }
  };

  const resolveIncident = async (id: number) => {
    const summary = (resolutionDrafts[id] || '').trim() || 'Resolved via operations console';
    try {
      await api.put(`/incidents/${id}/resolve`, { summary });
      await fetchIncidents();
    } catch {
      alert('Failed to resolve incident');
    }
  };

  useEffect(() => {
    fetchIncidents();
  }, [fetchIncidents]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100">Incident Tracking & Resolution</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">Escalated critical threshold breaches, investigation notes, and mitigation status</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-slate-900 dark:text-slate-200 rounded-lg text-sm"
          >
            <option value="all">All Statuses</option>
            <option value="open">Open</option>
            <option value="investigating">Investigating</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </select>
          <button
            onClick={fetchIncidents}
            className="flex items-center gap-2 px-3.5 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-300 dark:border-slate-700 rounded-lg text-sm font-medium transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {incidents.length === 0 ? (
        <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-8 text-center text-slate-500 shadow-sm">
          <Flame className="w-8 h-8 text-slate-400 dark:text-slate-600 mx-auto mb-2" />
          <p className="text-slate-700 dark:text-slate-400 font-medium">No system incidents recorded.</p>
          <p className="text-xs text-slate-500 dark:text-slate-600 mt-1">Critical threshold breaches automatically create incidents here.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {incidents.map((inc) => {
            const isExpanded = expandedId === inc.id;
            const isResolved = inc.status === 'resolved' || inc.status === 'closed';
            return (
              <div key={inc.id} className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
                <div className="p-4 sm:p-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span className={`px-2 py-0.5 rounded text-xs uppercase font-semibold ${
                        isResolved
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950 dark:text-emerald-400 dark:border-emerald-800'
                          : inc.status === 'investigating'
                          ? 'bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950 dark:text-amber-400 dark:border-amber-800'
                          : 'bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950 dark:text-rose-400 dark:border-rose-800'
                      }`}>
                        {inc.status}
                      </span>
                      <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-sm">{inc.title}</h3>
                      <Link to={`/servers/${inc.server_id}`} className="text-xs text-blue-600 dark:text-blue-400 hover:underline">
                        ({inc.server_name || `Server #${inc.server_id}`})
                      </Link>
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-400">{inc.description}</p>
                    <p className="text-[11px] text-slate-500">
                      Opened {new Date(inc.created_at).toLocaleString()}
                      {inc.resolved_at ? ` • Resolved ${new Date(inc.resolved_at).toLocaleString()}` : ''}
                      {inc.notes && inc.notes.length > 0 ? ` • ${inc.notes.length} note(s)` : ''}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {canManage && !isResolved && (
                      <select
                        value={inc.status}
                        onChange={(e) => updateStatus(inc.id, e.target.value as IncidentStatus)}
                        className="px-2.5 py-1.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-lg text-xs text-slate-900 dark:text-slate-200"
                      >
                        <option value="open">Open</option>
                        <option value="investigating">Investigating</option>
                        <option value="acknowledged">Acknowledged</option>
                      </select>
                    )}
                    <button
                      onClick={() => setExpandedId(isExpanded ? null : inc.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-300 rounded-lg text-xs transition"
                    >
                      {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      Details & Notes
                    </button>
                  </div>
                </div>

                {isExpanded && (
                  <div className="border-t border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-950/60 p-4 sm:p-5 space-y-4">
                    {inc.resolution_summary && (
                      <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 dark:bg-emerald-950/30 dark:border-emerald-900/50 text-xs dark:text-emerald-200">
                        <span className="font-semibold">Resolution Summary:</span> {inc.resolution_summary}
                      </div>
                    )}

                    <div className="space-y-2">
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                        Investigation Timeline
                      </h4>
                      {!inc.notes || inc.notes.length === 0 ? (
                        <p className="text-xs text-slate-500">No investigation notes logged yet.</p>
                      ) : (
                        <div className="space-y-2">
                          {inc.notes.map((n) => (
                            <div key={n.id} className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs">
                              <div className="flex flex-wrap items-center justify-between gap-1 text-slate-500 dark:text-slate-400 mb-1">
                                <span className="font-semibold text-slate-800 dark:text-slate-200">{n.author_username || `User #${n.user_id}`}</span>
                                <span>{new Date(n.created_at).toLocaleString()}</span>
                              </div>
                              <p className="text-slate-700 dark:text-slate-300 break-words">{n.note}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    {canManage && (
                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-slate-200 dark:border-slate-800">
                        <div className="flex flex-col sm:flex-row gap-2">
                          <input
                            type="text"
                            placeholder="Add root-cause or mitigation note..."
                            value={noteDrafts[inc.id] || ''}
                            onChange={(e) => setNoteDrafts((prev) => ({ ...prev, [inc.id]: e.target.value }))}
                            className="flex-1 px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg text-xs text-slate-900 dark:text-slate-100"
                          />
                          <button
                            onClick={() => addNote(inc.id)}
                            className="inline-flex items-center justify-center gap-1 px-3 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-medium whitespace-nowrap"
                          >
                            <MessageSquarePlus className="w-3.5 h-3.5" /> Add Note
                          </button>
                        </div>

                        {!isResolved && (
                          <div className="flex flex-col sm:flex-row gap-2">
                            <input
                              type="text"
                              placeholder="Resolution summary (optional)..."
                              value={resolutionDrafts[inc.id] || ''}
                              onChange={(e) => setResolutionDrafts((prev) => ({ ...prev, [inc.id]: e.target.value }))}
                              className="flex-1 px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg text-xs text-slate-900 dark:text-slate-100"
                            />
                            <button
                              onClick={() => resolveIncident(inc.id)}
                              className="inline-flex items-center justify-center gap-1 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-medium whitespace-nowrap"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
