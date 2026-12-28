import React, { useEffect, useRef, useState } from 'react';
import {
  Bot,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Loader2,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Terminal,
  Trash2,
  User as UserIcon,
  Wrench,
} from 'lucide-react';
import { useAssistant } from '../contexts/AssistantContext';
import { AssistantToolTrace } from '../types';

const MAX_INPUT_CHARS = 2000;

/**
 * Safely renders inline **bold** and `code` tokens as React nodes (zero HTML injection).
 */
function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900 dark:text-slate-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-slate-200/80 dark:bg-slate-800/90 text-blue-700 dark:text-blue-300 font-mono text-[11px] border border-slate-300/70 dark:border-slate-700/70"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function CodeBlock({ lang, code }: { lang: string; code: string }) {
  const [copied, setCopied] = useState(false);
  const norm = lang.trim().toLowerCase();
  const label =
    norm === 'bash' || norm === 'sh' || norm === 'shell'
      ? 'Suggested command'
      : norm === 'log' || norm === 'syslog'
      ? 'Logs / Process output'
      : norm
      ? norm
      : 'Output';

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore clipboard errors in restricted browsers
    }
  };

  return (
    <div className="my-2 rounded-lg overflow-hidden border border-slate-300 dark:border-slate-700/80 bg-slate-900 dark:bg-slate-950">
      <div className="px-2.5 py-1.5 bg-slate-800 dark:bg-slate-900/90 border-b border-slate-700 dark:border-slate-800 flex items-center justify-between text-[10px]">
        <span className="inline-flex items-center gap-1.5 font-medium uppercase tracking-wider text-slate-300 dark:text-slate-400">
          <Terminal className="w-3 h-3 text-blue-400" />
          {label}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-slate-300 dark:text-slate-400 hover:text-white hover:bg-slate-700 dark:hover:bg-slate-800 transition"
          title="Copy to clipboard"
        >
          {copied ? (
            <>
              <Check className="w-3 h-3 text-emerald-400" />
              <span className="text-emerald-400">Copied</span>
            </>
          ) : (
            <>
              <Copy className="w-3 h-3" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="p-2.5 text-[11px] leading-relaxed font-mono text-emerald-200/95 overflow-x-auto whitespace-pre">
        {code}
      </pre>
    </div>
  );
}

function splitTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim());
}

function isTableSeparator(line: string): boolean {
  const trimmed = line.trim();
  return /^\|?[\s:\-]+\|[\s:\-|]+\|?$/.test(trimmed);
}

function FormattedMessage({ content }: { content: string }) {
  const lines = content.split('\n');
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    // 1. Fenced code blocks (```lang ... ```)
    if (trimmed.startsWith('```')) {
      const lang = trimmed.slice(3).trim();
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1; // skip closing ```
      blocks.push(<CodeBlock key={`code-${i}`} lang={lang} code={codeLines.join('\n')} />);
      continue;
    }

    // 2. Markdown tables (| h1 | h2 | \n | --- | --- | \n | c1 | c2 |)
    if (
      trimmed.startsWith('|') &&
      i + 1 < lines.length &&
      isTableSeparator(lines[i + 1])
    ) {
      const headers = splitTableRow(rawLine);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        rows.push(splitTableRow(lines[i]));
        i += 1;
      }
      blocks.push(
        <div key={`tbl-${i}`} className="my-2 overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
          <table className="w-full text-[11px] text-left border-collapse">
            <thead className="bg-slate-100 dark:bg-slate-950 text-slate-600 dark:text-slate-400 uppercase tracking-wider text-[10px]">
              <tr>
                {headers.map((h, hi) => (
                  <th key={hi} className="px-2.5 py-2 font-semibold border-b border-slate-200 dark:border-slate-800 whitespace-nowrap">
                    {renderInline(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70 bg-white dark:bg-slate-900/40">
              {rows.map((row, ri) => (
                <tr key={ri} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  {row.map((cell, ci) => (
                    <td key={ci} className="px-2.5 py-1.5 text-slate-800 dark:text-slate-200 whitespace-nowrap tabular-nums">
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // 3. Headings (### Heading)
    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      blocks.push(
        <h4 key={`h-${i}`} className="text-xs font-semibold uppercase tracking-wider text-blue-600 dark:text-blue-300 pt-1.5 pb-0.5">
          {renderInline(headingMatch[2])}
        </h4>
      );
      i += 1;
      continue;
    }

    // 4. Bullet lists (- / *)
    if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      const items: string[] = [];
      while (i < lines.length && (lines[i].trim().startsWith('- ') || lines[i].trim().startsWith('* '))) {
        items.push(lines[i].trim().slice(2));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="list-disc pl-5 space-y-1 text-slate-800 dark:text-slate-200">
          {items.map((item, idx) => (
            <li key={idx} className="leading-relaxed">
              {renderInline(item)}
            </li>
          ))}
        </ul>
      );
      continue;
    }

    // 5. Numbered lists (1. ...)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="list-decimal pl-5 space-y-1 text-slate-800 dark:text-slate-200">
          {items.map((item, idx) => (
            <li key={idx} className="leading-relaxed">
              {renderInline(item)}
            </li>
          ))}
        </ol>
      );
      continue;
    }

    // 6. Blank line spacer
    if (!trimmed) {
      blocks.push(<div key={`sp-${i}`} className="h-1" />);
      i += 1;
      continue;
    }

    // 7. Standard paragraph
    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed whitespace-pre-wrap break-words">
        {renderInline(rawLine)}
      </p>
    );
    i += 1;
  }

  return <div className="space-y-1 text-sm">{blocks}</div>;
}

function ToolTraceList({ traces }: { traces: AssistantToolTrace[] }) {
  const [expanded, setExpanded] = useState(false);
  if (!traces.length) return null;

  return (
    <div className="mt-2.5 pt-2 border-t border-slate-200 dark:border-slate-800/80">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200 transition"
      >
        <Wrench className="w-3 h-3" />
        <span>
          {traces.length} read-only tool{traces.length === 1 ? '' : 's'} consulted
        </span>
        {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
      </button>
      {expanded && (
        <ul className="mt-2 space-y-1.5">
          {traces.map((t, idx) => (
            <li
              key={`${t.tool}-${idx}`}
              className="text-[11px] bg-slate-50 dark:bg-slate-950/80 border border-slate-200 dark:border-slate-800 rounded-md px-2.5 py-1.5 flex flex-wrap items-center gap-1.5"
            >
              <span
                className={`px-1.5 py-0.5 rounded uppercase font-semibold text-[10px] ${
                  t.status === 'ok'
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950 dark:text-emerald-400 dark:border-emerald-800/70'
                    : t.status === 'blocked'
                    ? 'bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950 dark:text-amber-400 dark:border-amber-800/70'
                    : 'bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950 dark:text-rose-400 dark:border-rose-800/70'
                }`}
              >
                {t.status}
              </span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{t.tool}</span>
              <span className="text-slate-600 dark:text-slate-400">— {t.summary}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function InvestigatingIndicator() {
  const [elapsedMs, setElapsedMs] = useState(0);

  useEffect(() => {
    const start = Date.now();
    const timer = setInterval(() => {
      setElapsedMs(Date.now() - start);
    }, 200);
    return () => clearInterval(timer);
  }, []);

  const stageLabel =
    elapsedMs < 1200
      ? 'Checking system scope & context...'
      : elapsedMs < 3500
      ? 'Querying live server metrics, alerts & logs...'
      : 'Synthesizing diagnostic summary...';

  return (
    <div className="flex gap-3 justify-start">
      <div className="w-7 h-7 rounded-lg bg-blue-50 text-blue-600 border border-blue-200 dark:bg-blue-600/20 dark:text-blue-400 dark:border-blue-500/30 flex items-center justify-center flex-shrink-0">
        <Bot className="w-4 h-4 animate-pulse" />
      </div>
      <div className="bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl rounded-bl-sm px-4 py-3 text-xs text-slate-700 dark:text-slate-300 flex items-center gap-2.5">
        <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-600 dark:text-blue-400 flex-shrink-0" />
        <span>{stageLabel}</span>
        <span className="text-[10px] font-mono text-slate-500 tabular-nums">
          {(elapsedMs / 1000).toFixed(1)}s
        </span>
      </div>
    </div>
  );
}

interface AssistantChatProps {
  variant?: 'drawer' | 'page';
}

export const AssistantChat: React.FC<AssistantChatProps> = ({ variant = 'page' }) => {
  const {
    messages,
    isSending,
    status,
    servers,
    focusedServerId,
    setFocusedServerId,
    sendMessage,
    clearConversation,
  } = useAssistant();
  const [draft, setDraft] = useState('');
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const text = draft.trim();
    if (!text || isSending) return;
    setDraft('');
    await sendMessage(text);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const focusedServer = focusedServerId
    ? servers.find((s) => s.id === focusedServerId)
    : servers[0];

  const dynamicStarterPrompts = [
    focusedServer
      ? `Why is ${focusedServer.name} CPU high?`
      : 'Which servers have high CPU or memory usage?',
    'Which servers have low disk space?',
    'Show me recent critical alerts',
    'Give me a system health overview',
    ...(status?.suggested_questions || []),
  ].filter((val, idx, arr) => arr.indexOf(val) === idx);

  const lastMessage = messages[messages.length - 1];
  const contextualSuggestions =
    lastMessage && lastMessage.role === 'assistant' && !lastMessage.isError
      ? lastMessage.suggestions || []
      : [];

  return (
    <div className="flex flex-col h-full min-h-0">
      {/* Toolbar: focused server + clear */}
      <div className="px-3 sm:px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900/50 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0 flex-1 sm:flex-initial">
          <label
            htmlFor={`assistant-server-focus-${variant}`}
            className="text-[11px] font-medium text-slate-600 dark:text-slate-400 whitespace-nowrap"
          >
            Focus:
          </label>
          <select
            id={`assistant-server-focus-${variant}`}
            value={focusedServerId ?? ''}
            onChange={(e) => setFocusedServerId(e.target.value ? Number(e.target.value) : null)}
            className="flex-1 sm:flex-none min-w-0 px-2.5 py-1 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-md text-xs text-slate-800 dark:text-slate-200 max-w-full sm:max-w-[210px] focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            <option value="">All monitored servers</option>
            {servers.map((srv) => (
              <option key={srv.id} value={srv.id}>
                #{srv.id} {srv.name} ({srv.status})
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <span
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70"
            title="Restricted strictly to Automated Remote Server Health Monitor topics"
          >
            <ShieldCheck className="w-3 h-3" />
            System only
          </span>
          {messages.length > 0 && (
            <button
              type="button"
              onClick={clearConversation}
              className="inline-flex items-center gap-1 px-2 py-1 text-[11px] text-slate-600 dark:text-slate-400 hover:text-rose-600 dark:hover:text-rose-300 hover:bg-rose-50 dark:hover:bg-rose-950/30 rounded-md transition"
              title="Start a new conversation"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span className={variant === 'drawer' ? 'sr-only' : ''}>Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col justify-center items-center text-center px-3 py-6">
            <div className="w-12 h-12 rounded-2xl bg-blue-50 border border-blue-200 text-blue-600 dark:bg-blue-600/15 dark:border-blue-500/30 dark:text-blue-400 flex items-center justify-center mb-3">
              <Sparkles className="w-6 h-6" />
            </div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Ask about your monitoring system</h3>
            <p className="text-xs text-slate-600 dark:text-slate-400 mt-1 max-w-md leading-relaxed">
              Ask natural-language questions about your servers, live CPU/RAM/disk metrics, alerts,
              incidents, logs, SLA reports, or suggested read-only commands. Off-topic questions are
              politely declined.
            </p>
            <div className="mt-5 w-full max-w-lg grid grid-cols-1 sm:grid-cols-2 gap-2">
              {dynamicStarterPrompts.slice(0, variant === 'drawer' ? 4 : 6).map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => sendMessage(prompt)}
                  disabled={isSending}
                  className="text-left px-3 py-2.5 rounded-lg bg-slate-50 hover:bg-slate-100 dark:bg-slate-900 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 text-xs text-slate-800 dark:text-slate-200 transition"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg) => {
              const isUser = msg.role === 'user';
              const isOutOfScope = !isUser && msg.in_scope === false;

              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                >
                  {!isUser && (
                    <div
                      className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5 ${
                        msg.isError
                          ? 'bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950 dark:text-rose-400 dark:border-rose-800'
                          : isOutOfScope
                          ? 'bg-amber-50 text-amber-600 border border-amber-200 dark:bg-amber-950 dark:text-amber-400 dark:border-amber-800'
                          : 'bg-blue-50 text-blue-600 border border-blue-200 dark:bg-blue-600/20 dark:text-blue-400 dark:border-blue-500/30'
                      }`}
                    >
                      {isOutOfScope ? (
                        <ShieldAlert className="w-4 h-4" />
                      ) : (
                        <Bot className="w-4 h-4" />
                      )}
                    </div>
                  )}

                  <div
                    className={`max-w-[90%] rounded-2xl px-4 py-3 text-sm ${
                      isUser
                        ? 'bg-blue-600 text-white rounded-br-sm'
                        : msg.isError
                        ? 'bg-rose-50 border border-rose-200 text-rose-800 dark:bg-rose-950/50 dark:border-rose-800/80 dark:text-rose-200 rounded-bl-sm'
                        : isOutOfScope
                        ? 'bg-amber-50 border border-amber-200 text-amber-900 dark:bg-amber-950/30 dark:border-amber-800/70 dark:text-amber-100 rounded-bl-sm'
                        : 'bg-slate-100 border border-slate-200 text-slate-800 dark:bg-slate-900 dark:border-slate-800 dark:text-slate-200 rounded-bl-sm'
                    }`}
                  >
                    {isOutOfScope && (
                      <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-amber-700 dark:text-amber-400">
                        Out of scope — system questions only
                      </div>
                    )}

                    {isUser ? (
                      <p className="leading-relaxed whitespace-pre-wrap break-words">{msg.content}</p>
                    ) : (
                      <FormattedMessage content={msg.content} />
                    )}

                    {!isUser && msg.fallback_used && msg.note && (
                      <p className="mt-2 text-[11px] text-amber-800 dark:text-amber-300/90 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900/60 rounded px-2 py-1">
                        {msg.note}
                      </p>
                    )}

                    {!isUser && msg.tools_used && msg.tools_used.length > 0 && (
                      <ToolTraceList traces={msg.tools_used} />
                    )}

                    <div
                      className={`mt-2 flex items-center gap-2 text-[10px] ${
                        isUser ? 'text-blue-100/90 justify-end' : 'text-slate-500'
                      }`}
                    >
                      <span>
                        {new Date(msg.created_at).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                      {!isUser && !msg.isError && msg.mode && (
                        <>
                          <span>•</span>
                          <span>
                            {msg.mode === 'llm'
                              ? `LLM${msg.model ? ` (${msg.model})` : ''}`
                              : 'Built-in Data Engine'}
                          </span>
                        </>
                      )}
                    </div>
                  </div>

                  {isUser && (
                    <div className="w-7 h-7 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center text-slate-600 dark:text-slate-300 flex-shrink-0 mt-0.5">
                      <UserIcon className="w-4 h-4" />
                    </div>
                  )}
                </div>
              );
            })}

            {isSending && <InvestigatingIndicator />}

            {!isSending && contextualSuggestions.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {contextualSuggestions.slice(0, 3).map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => sendMessage(s)}
                    className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-900 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 text-[11px] text-slate-700 dark:text-slate-300 transition"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </>
        )}
        <div ref={endRef} />
      </div>

      {/* Composer */}
      <form onSubmit={handleSubmit} className="p-3 border-t border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900/60">
        <div className="flex items-end gap-2">
          <textarea
            rows={2}
            maxLength={MAX_INPUT_CHARS}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="e.g. Why is Server-01 CPU high? Which servers have low disk space?"
            className="flex-1 resize-none px-3.5 py-2.5 bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-xl text-base sm:text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 dark:placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-blue-600/60 focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={!draft.trim() || isSending}
            className="h-[42px] px-4 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed text-white flex items-center justify-center gap-1.5 text-sm font-medium transition flex-shrink-0"
            aria-label="Send message"
          >
            {isSending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </button>
        </div>
        <div className="mt-1.5 flex items-center justify-between gap-2 text-[10px] text-slate-500 px-1">
          <span className="truncate">
            <span className="hidden sm:inline">Enter to send • Shift+Enter for newline • </span>
            Read-only advisory mode
          </span>
          <span className="flex-shrink-0 tabular-nums">
            {draft.length}/{MAX_INPUT_CHARS}
          </span>
        </div>
      </form>
    </div>
  );
};
