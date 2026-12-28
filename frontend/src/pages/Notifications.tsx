import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { NotificationSettings } from '../types';
import { Bell, Send, CheckCircle2, MessageSquare, AlertTriangle } from 'lucide-react';

export const Notifications: React.FC = () => {
  const [channel, setChannel] = useState<'telegram' | 'discord'>('telegram');
  const [target, setTarget] = useState('');
  const [message, setMessage] = useState('Automated Server Health Monitor test notification');
  const [statusInfo, setStatusInfo] = useState<NotificationSettings | null>(null);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api
      .get<NotificationSettings>('/notifications')
      .then((res) => setStatusInfo(res.data))
      .catch(console.error);
  }, []);

  const handleTest = async () => {
    try {
      setSending(true);
      setTestResult(null);
      const res = await api.post('/notifications/test', {
        channel,
        target,
        message,
      });
      setTestResult({ success: Boolean(res.data.success), message: res.data.message });
    } catch (err: any) {
      setTestResult({
        success: false,
        message: err.response?.data?.detail || 'Failed to send notification test',
      });
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h2 className="text-lg sm:text-xl font-bold text-slate-100">Notification Channel Integrations</h2>
        <p className="text-sm text-slate-400">Dispatch instant incident & recovery alerts to Telegram and Discord</p>
      </div>

      {statusInfo && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-200">Telegram Bot API</p>
              <p className="text-[11px] text-slate-500 mt-0.5">
                {statusInfo.telegram_chat_configured ? 'Default chat ID configured' : 'Supply chat ID or set TELEGRAM_DEFAULT_CHAT_ID'}
              </p>
            </div>
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-medium border ${
                statusInfo.telegram_enabled
                  ? 'bg-emerald-950/60 border-emerald-800 text-emerald-400'
                  : 'bg-amber-950/60 border-amber-800 text-amber-400'
              }`}
            >
              {statusInfo.telegram_enabled ? 'Token Ready' : 'Not Configured'}
            </span>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-200">Discord Webhook</p>
              <p className="text-[11px] text-slate-500 mt-0.5">
                {statusInfo.discord_enabled ? 'Env webhook configured' : 'Supply webhook URL below or in .env'}
              </p>
            </div>
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-medium border ${
                statusInfo.discord_enabled
                  ? 'bg-emerald-950/60 border-emerald-800 text-emerald-400'
                  : 'bg-amber-950/60 border-amber-800 text-amber-400'
              }`}
            >
              {statusInfo.discord_enabled ? 'Webhook Ready' : 'Not Configured'}
            </span>
          </div>
        </div>
      )}

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 sm:p-6 space-y-5">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1">Select Channel</label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setChannel('telegram')}
              className={`p-3 rounded-lg border text-sm font-medium flex items-center justify-center gap-2 transition ${
                channel === 'telegram'
                  ? 'bg-blue-600/20 border-blue-500 text-blue-400'
                  : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
              }`}
            >
              <Send className="w-4 h-4" /> Telegram Bot API
            </button>
            <button
              type="button"
              onClick={() => setChannel('discord')}
              className={`p-3 rounded-lg border text-sm font-medium flex items-center justify-center gap-2 transition ${
                channel === 'discord'
                  ? 'bg-purple-600/20 border-purple-500 text-purple-400'
                  : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
              }`}
            >
              <MessageSquare className="w-4 h-4" /> Discord Webhooks
            </button>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1">
            {channel === 'telegram' ? 'Telegram Chat ID (leave blank to use .env default)' : 'Discord Webhook URL (leave blank to use .env default)'}
          </label>
          <input
            type="text"
            placeholder={channel === 'telegram' ? 'e.g. -100123456789' : 'https://discord.com/api/webhooks/...'}
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100 focus:outline-none focus:border-blue-500"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1">Test Message</label>
          <input
            type="text"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100 focus:outline-none focus:border-blue-500"
          />
        </div>

        <button
          onClick={handleTest}
          disabled={sending}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition"
        >
          <Bell className="w-4 h-4" /> {sending ? 'Sending...' : 'Send Test Notification'}
        </button>

        {testResult && (
          <div
            className={`p-3 rounded-lg border text-xs flex items-center gap-2 ${
              testResult.success
                ? 'bg-emerald-950/50 border-emerald-800 text-emerald-300'
                : 'bg-amber-950/50 border-amber-800 text-amber-300'
            }`}
          >
            {testResult.success ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0" />
            )}
            {testResult.message}
          </div>
        )}
      </div>
    </div>
  );
};
