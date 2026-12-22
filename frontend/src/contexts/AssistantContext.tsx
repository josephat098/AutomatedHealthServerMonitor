import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, extractApiError } from '../services/api';
import { useAuth } from './AuthContext';
import {
  AssistantChatMessage,
  AssistantChatResponse,
  AssistantStatus,
  Server,
} from '../types';

interface AssistantContextType {
  messages: AssistantChatMessage[];
  isOpen: boolean;
  isSending: boolean;
  status: AssistantStatus | null;
  servers: Server[];
  focusedServerId: number | null;
  setFocusedServerId: (id: number | null) => void;
  openDrawer: () => void;
  openDrawerWithServer: (serverId: number | null) => void;
  closeDrawer: () => void;
  toggleDrawer: () => void;
  sendMessage: (content: string) => Promise<void>;
  clearConversation: () => void;
  refreshStatus: () => Promise<void>;
}

const AssistantContext = createContext<AssistantContextType | undefined>(undefined);

const MAX_HISTORY_TO_SEND = 20;
const MAX_PERSISTED_MESSAGES = 60;

function storageKey(userId: number | undefined): string | null {
  return userId ? `hm_assistant_msgs_${userId}` : null;
}

function loadMessages(userId: number | undefined): AssistantChatMessage[] {
  const key = storageKey(userId);
  if (!key) return [];
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.slice(-MAX_PERSISTED_MESSAGES) : [];
  } catch {
    sessionStorage.removeItem(key);
    return [];
  }
}

export const AssistantProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, user } = useAuth();
  const [messages, setMessages] = useState<AssistantChatMessage[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [status, setStatus] = useState<AssistantStatus | null>(null);
  const [servers, setServers] = useState<Server[]>([]);
  const [focusedServerId, setFocusedServerId] = useState<number | null>(null);

  const refreshStatus = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const res = await api.get<AssistantStatus>('/assistant/status');
      setStatus(res.data);
    } catch {
      // Keep UI functional even if status check transiently fails
    }
  }, [isAuthenticated]);

  const refreshServers = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const res = await api.get<Server[]>('/servers');
      setServers(res.data);
    } catch {
      // Ignore if user lacks server list permission
    }
  }, [isAuthenticated]);

  // Reset or hydrate conversation cleanly when auth state or user changes
  useEffect(() => {
    if (!isAuthenticated) {
      // Clear any previous user session entries cleanly on logout
      try {
        Object.keys(sessionStorage)
          .filter((k) => k.startsWith('hm_assistant_msgs_'))
          .forEach((k) => sessionStorage.removeItem(k));
      } catch {
        // ignore storage errors
      }
      setMessages([]);
      setIsOpen(false);
      setStatus(null);
      setServers([]);
      setFocusedServerId(null);
      return;
    }
    setMessages(loadMessages(user?.id));
    refreshStatus();
    refreshServers();
  }, [isAuthenticated, user?.id, refreshStatus, refreshServers]);

  // Persist current conversation within the browser tab (per user)
  useEffect(() => {
    const key = storageKey(user?.id);
    if (!isAuthenticated || !key) return;
    try {
      if (messages.length === 0) {
        sessionStorage.removeItem(key);
      } else {
        sessionStorage.setItem(key, JSON.stringify(messages.slice(-MAX_PERSISTED_MESSAGES)));
      }
    } catch {
      // ignore quota errors
    }
  }, [isAuthenticated, messages, user?.id]);

  const openDrawer = useCallback(() => {
    setIsOpen(true);
    refreshServers();
  }, [refreshServers]);

  const openDrawerWithServer = useCallback(
    (serverId: number | null) => {
      setFocusedServerId(serverId);
      setIsOpen(true);
      refreshServers();
    },
    [refreshServers]
  );

  const closeDrawer = useCallback(() => setIsOpen(false), []);
  const toggleDrawer = useCallback(() => {
    setIsOpen((prev) => {
      const next = !prev;
      if (next) refreshServers();
      return next;
    });
  }, [refreshServers]);

  const clearConversation = useCallback(() => {
    setMessages([]);
  }, []);

  const sendMessage = useCallback(
    async (rawText: string) => {
      const text = rawText.trim();
      if (!text || isSending || !isAuthenticated) return;

      const userMsg: AssistantChatMessage = {
        id: `u-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        role: 'user',
        content: text,
        created_at: new Date().toISOString(),
      };

      const historyForApi = [...messages, userMsg]
        .filter((m) => !m.isError)
        .slice(-MAX_HISTORY_TO_SEND)
        .map((m) => ({ role: m.role, content: m.content }));

      setMessages((prev) => [...prev, userMsg]);
      setIsSending(true);

      try {
        const res = await api.post<AssistantChatResponse>(
          '/assistant/chat',
          {
            messages: historyForApi,
            server_id: focusedServerId,
          },
          { timeout: 65000 }
        );
        const data = res.data;
        const assistantMsg: AssistantChatMessage = {
          id: `a-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          role: 'assistant',
          content: data.reply,
          created_at: data.created_at || new Date().toISOString(),
          in_scope: data.in_scope,
          mode: data.mode,
          model: data.model,
          tools_used: data.tools_used || [],
          suggestions: data.suggestions || [],
          fallback_used: data.fallback_used,
          note: data.note,
        };
        setMessages((prev) => [...prev, assistantMsg]);
      } catch (err) {
        const errorMsg: AssistantChatMessage = {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content: extractApiError(err, 'Unable to reach the AI Assistant right now. Please try again.'),
          created_at: new Date().toISOString(),
          isError: true,
        };
        setMessages((prev) => [...prev, errorMsg]);
      } finally {
        setIsSending(false);
      }
    },
    [focusedServerId, isAuthenticated, isSending, messages]
  );

  return (
    <AssistantContext.Provider
      value={{
        messages,
        isOpen,
        isSending,
        status,
        servers,
        focusedServerId,
        setFocusedServerId,
        openDrawer,
        openDrawerWithServer,
        closeDrawer,
        toggleDrawer,
        sendMessage,
        clearConversation,
        refreshStatus,
      }}
    >
      {children}
    </AssistantContext.Provider>
  );
};

export const useAssistant = () => {
  const ctx = useContext(AssistantContext);
  if (!ctx) {
    throw new Error('useAssistant must be used within an AssistantProvider');
  }
  return ctx;
};
