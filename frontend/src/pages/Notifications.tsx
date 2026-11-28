import React, { useState } from 'react';
import { api } from '../services/api';
import { Bell, Send, CheckCircle2, MessageSquare } from 'lucide-react';

export const Notifications: React.FC = () => {
  const [channel, setChannel] = useState<'telegram' | 'discord'>('telegram');
  const [target, setTarget] = useState('');
  const [testStatus, setTestStatus] = useState<string | null>(null);

  const handleTest = async () => {
    try {
      const res = await api.post('/notifications/test', {
        channel,
        target,
        message: 'Antigravity Health Monitor test alert!',
      });
      setTestStatus(res.data.message);
    } catch (err: any) {
      setTestStatus('Failed to send notification test');
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Notification Channel Integrations</h2>
        <p className="text-sm text-slate-400">Dispatch instant incident & recovery alerts to Telegram and Discord</p>
      </div>

      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-6 space-y-5">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1">Select Channel</label>
          <div className="grid grid-cols-2 gap-3">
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
            {channel === 'telegram' ? 'Telegram Chat ID' : 'Discord Webhook URL'}
          </label>
          <input
            type="text"
            placeholder={channel === 'telegram' ? 'e.g. -100123456789' : 'https://discord.com/api/webhooks/...'}
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-100 focus:outline-none focus:border-blue-500"
          />
        </div>

        <button
          onClick={handleTest}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition"
        >
          <Bell className="w-4 h-4" /> Send Test Notification
        </button>

        {testStatus && (
          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            {testStatus}
          </div>
        )}
      </div>
    </div>
  );
};
