import { useEffect, useRef, useState } from 'react';
import { API_BASE_URL } from '../services/api';

export function buildTelemetryWsUrl(token: string | null): string {
  if (!token || typeof window === 'undefined') return '';
  const explicitWsUrl = (import.meta.env.VITE_WS_URL as string | undefined)?.trim();
  if (explicitWsUrl) {
    const base = explicitWsUrl.replace(/\/+$/, '');
    return `${base}?token=${encodeURIComponent(token)}`;
  }
  if (/^https?:\/\//i.test(API_BASE_URL)) {
    const wsBase = API_BASE_URL.replace(/^http/i, 'ws').replace(/\/+$/, '');
    return `${wsBase}/monitoring/ws?token=${encodeURIComponent(token)}`;
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const basePath = API_BASE_URL.startsWith('/') ? API_BASE_URL : `/${API_BASE_URL}`;
  return `${protocol}//${window.location.host}${basePath}/monitoring/ws?token=${encodeURIComponent(token)}`;
}

export function useWebSocket(url: string) {
  const [data, setData] = useState<any>(null);
  const [isConnected, setIsConnected] = useState(false);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!url) {
      setIsConnected(false);
      return;
    }

    let cancelled = false;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let heartbeatTimer: ReturnType<typeof setInterval> | null = null;

    const connect = () => {
      if (cancelled) return;
      try {
        const socket = new WebSocket(url);
        ws.current = socket;

        socket.onopen = () => {
          if (cancelled) {
            socket.close();
            return;
          }
          setIsConnected(true);
          heartbeatTimer = setInterval(() => {
            if (socket.readyState === WebSocket.OPEN) {
              socket.send('ping');
            }
          }, 30000);
        };

        socket.onclose = () => {
          setIsConnected(false);
          if (heartbeatTimer) {
            clearInterval(heartbeatTimer);
            heartbeatTimer = null;
          }
          if (!cancelled) {
            reconnectTimer = setTimeout(connect, 5000);
          }
        };

        socket.onerror = () => {
          setIsConnected(false);
        };

        socket.onmessage = (event) => {
          try {
            const parsed = JSON.parse(event.data);
            setData(parsed);
          } catch {
            setData(event.data);
          }
        };
      } catch {
        setIsConnected(false);
      }
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (heartbeatTimer) clearInterval(heartbeatTimer);
      ws.current?.close();
    };
  }, [url]);

  return { data, isConnected };
}
