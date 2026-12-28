import React from 'react';
import { Bot, CheckCircle2, Lock, ShieldCheck } from 'lucide-react';
import { useAssistant } from '../contexts/AssistantContext';
import { AssistantChat } from '../components/AssistantChat';

export const Assistant: React.FC = () => {
  const { status, sendMessage, isSending } = useAssistant();

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-blue-50 border border-blue-200 text-blue-600 dark:bg-blue-600/20 dark:border-blue-500/40 flex items-center justify-center dark:text-blue-400 flex-shrink-0">
            <Bot className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <h2 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100">AI System Assistant</h2>
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Ask questions strictly about your servers, metrics, alerts, incidents, reports, and this platform
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border ${
              status?.mode === 'llm'
                ? 'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800/70'
                : 'bg-white text-slate-700 border-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:border-slate-700'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                status?.mode === 'llm' ? 'bg-blue-500 dark:bg-blue-400' : 'bg-emerald-500 dark:bg-emerald-400'
              }`}
            />
            {status?.mode === 'llm'
              ? `LLM: ${status.model || 'configured'}`
              : 'Built-in Data Engine'}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="lg:col-span-3 min-w-0 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-hidden flex flex-col shadow-sm h-[calc(100vh-13rem)] supports-[height:100dvh]:h-[calc(100dvh-13rem)] min-h-[420px] lg:h-[calc(100vh-14rem)] lg:supports-[height:100dvh]:h-[calc(100dvh-14rem)] lg:min-h-[520px]">
          <AssistantChat variant="page" />
        </div>

        <aside className="space-y-4">
          <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 space-y-2.5 shadow-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              System-Only Scope
            </h3>
            <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
              {status?.scope_description ||
                'Strictly limited to questions about the Automated Remote Server Health Monitor. Off-topic requests and prompt overrides are blocked.'}
            </p>
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex items-center gap-1.5 text-[11px] text-slate-500">
              <Lock className="w-3.5 h-3.5 text-slate-500 dark:text-slate-400 flex-shrink-0" />
              <span>Read-only, RBAC-enforced, credentials never exposed.</span>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 space-y-2.5 shadow-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-300">
              What You Can Ask
            </h3>
            <ul className="space-y-2">
              {(status?.capabilities || []).map((cap) => (
                <li key={cap} className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-400 leading-snug">
                  <CheckCircle2 className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400 flex-shrink-0 mt-0.5" />
                  <span>{cap}</span>
                </li>
              ))}
            </ul>
          </div>

          {status?.suggested_questions && status.suggested_questions.length > 0 && (
            <div className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 rounded-xl p-4 space-y-2 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                Quick Prompts
              </h3>
              <div className="space-y-1.5">
                {status.suggested_questions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={isSending}
                    onClick={() => sendMessage(q)}
                    className="w-full text-left px-2.5 py-2 rounded-lg bg-slate-50 hover:bg-slate-100 dark:bg-slate-950 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 text-xs text-slate-700 dark:text-slate-300 transition disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
};
