import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Bot, Maximize2, PanelRightClose, PanelRightOpen, X } from 'lucide-react';
import { useAssistant } from '../contexts/AssistantContext';
import { AssistantChat } from './AssistantChat';

export const AssistantDrawer: React.FC = () => {
  const { isOpen, closeDrawer, toggleDrawer, status, setFocusedServerId } = useAssistant();
  const [docked, setDocked] = useState(false);
  const location = useLocation();
  const onAssistantPage = location.pathname === '/assistant';

  // Auto-focus server context when viewing a specific server detail page
  useEffect(() => {
    const match = location.pathname.match(/^\/servers\/(\d+)$/);
    if (match) {
      setFocusedServerId(Number(match[1]));
    }
  }, [location.pathname, setFocusedServerId]);

  if (onAssistantPage) {
    return null;
  }

  return (
    <>
      {!isOpen && (
        <button
          type="button"
          onClick={toggleDrawer}
          className="fixed bottom-4 right-4 sm:bottom-6 sm:right-6 z-30 flex items-center gap-2 px-3.5 py-2.5 sm:px-4 sm:py-3 rounded-full bg-blue-600 hover:bg-blue-500 text-white shadow-xl shadow-blue-900/40 border border-blue-400/30 text-sm font-medium transition hover:scale-[1.02]"
          title="Open System AI Assistant"
          aria-label="Open System AI Assistant"
        >
          <Bot className="w-5 h-5" />
          <span>Ask AI</span>
        </button>
      )}

      {isOpen && (
        <div
          className={
            docked
              ? 'fixed inset-y-0 right-0 z-50 w-full sm:w-[520px] bg-white dark:bg-slate-950 border-l border-slate-200 dark:border-slate-700/80 shadow-2xl shadow-slate-900/20 dark:shadow-black/60 flex flex-col overflow-hidden'
              : 'fixed inset-0 sm:inset-auto sm:bottom-4 sm:right-4 z-50 w-full sm:w-[440px] h-screen supports-[height:100dvh]:h-dvh sm:h-[640px] sm:max-h-[calc(100vh-2rem)] sm:supports-[height:100dvh]:max-h-[calc(100dvh-2rem)] bg-white dark:bg-slate-950 sm:border sm:border-slate-200 dark:sm:border-slate-700/80 rounded-none sm:rounded-2xl shadow-2xl shadow-slate-900/20 dark:shadow-black/60 flex flex-col overflow-hidden'
          }
          role="dialog"
          aria-label="Server Monitor AI Assistant"
        >
          <div className="px-4 py-3 bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white flex-shrink-0">
                <Bot className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">
                  System AI Assistant
                </h2>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                  {status?.mode === 'llm'
                    ? `LLM Connected (${status.model || 'custom'})`
                    : 'Built-in Data Engine • Read-only'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1 flex-shrink-0">
              <button
                type="button"
                onClick={() => setDocked((prev) => !prev)}
                className="p-1.5 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100 hover:bg-slate-200/70 dark:hover:bg-slate-800 rounded-lg transition hidden sm:inline-flex"
                title={docked ? 'Undock to compact widget' : 'Dock full-height side panel'}
                aria-label={docked ? 'Undock assistant panel' : 'Dock assistant panel'}
              >
                {docked ? (
                  <PanelRightClose className="w-4 h-4" />
                ) : (
                  <PanelRightOpen className="w-4 h-4" />
                )}
              </button>
              <Link
                to="/assistant"
                onClick={closeDrawer}
                className="p-1.5 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100 hover:bg-slate-200/70 dark:hover:bg-slate-800 rounded-lg transition"
                title="Open full page"
              >
                <Maximize2 className="w-4 h-4" />
              </Link>
              <button
                type="button"
                onClick={closeDrawer}
                className="p-1.5 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100 hover:bg-slate-200/70 dark:hover:bg-slate-800 rounded-lg transition"
                title="Close assistant"
                aria-label="Close assistant"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="flex-1 min-h-0 flex flex-col">
            <AssistantChat variant="drawer" />
          </div>
        </div>
      )}
    </>
  );
};
