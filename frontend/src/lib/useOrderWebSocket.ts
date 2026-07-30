import { useEffect, useState, useRef } from 'react';
import { getAccessToken } from '../api/client';
import type { Order } from '../types';

interface UseOrderWebSocketOptions {
  orderId?: number;
  onStatusUpdate?: (updatedOrder: Partial<Order>) => void;
}

export function useOrderWebSocket({ orderId, onStatusUpdate }: UseOrderWebSocketOptions) {
  const [isConnected, setIsConnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!orderId || typeof window === 'undefined' || !window.WebSocket) {
      return;
    }

    const token = getAccessToken();
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/ws/orders/${orderId}/?token=${token || ''}`;

    try {
      const socket = new WebSocket(wsUrl);
      socketRef.current = socket;

      socket.onopen = () => {
        setIsConnected(true);
      };

      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === 'ORDER_STATUS_CHANGED' && onStatusUpdate) {
            onStatusUpdate(payload.data);
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message', e);
        }
      };

      socket.onclose = () => {
        setIsConnected(false);
      };

      socket.onerror = () => {
        setIsConnected(false);
      };

      return () => {
        socket.close();
      };
    } catch {
      setIsConnected(false);
    }
  }, [orderId, onStatusUpdate]);

  return {
    isConnected,
  };
}
