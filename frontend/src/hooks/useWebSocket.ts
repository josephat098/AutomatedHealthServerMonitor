import { useEffect, useRef, useState } from 'react';

export function useWebSocket(url: string) {
  const [data, setData] = useState<any>(null);
  const [isConnected, setIsConnected] = useState(false);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    // Only connect if url is provided
    if (!url) return;

    try {
      ws.current = new WebSocket(url);

      ws.current.onopen = () => setIsConnected(true);
      ws.current.onclose = () => setIsConnected(false);
      ws.current.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data);
          setData(parsed);
        } catch {
          setData(event.data);
        }
      };
    } catch (err) {
      console.warn('WebSocket connection not initialized in offline/mock mode');
    }

    return () => {
      ws.current?.close();
    };
  }, [url]);

  return { data, isConnected };
}
