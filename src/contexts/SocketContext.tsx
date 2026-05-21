import { createContext, useContext, useEffect, useRef, useState, useCallback, ReactNode } from 'react';
import { io, Socket } from 'socket.io-client';
import { useAuth } from './AuthContext';
import { getAccessToken } from '../services/api';

export interface SocketNotification {
  id: string;
  type: 'workflow_complete' | 'document_parsed' | 'info';
  title: string;
  message: string;
  success: boolean;
  timestamp: Date;
  payload: Record<string, any>;
}

interface SocketContextType {
  socket: Socket | null;
  connected: boolean;
  notifications: SocketNotification[];
  dismissNotification: (id: string) => void;
  clearNotifications: () => void;
}

const SocketContext = createContext<SocketContextType>({
  socket: null,
  connected: false,
  notifications: [],
  dismissNotification: () => {},
  clearNotifications: () => {},
});

function makeId() {
  return Math.random().toString(36).slice(2, 10);
}

export function SocketProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();
  const socketRef = useRef<Socket | null>(null);
  const [connected, setConnected] = useState(false);
  const [notifications, setNotifications] = useState<SocketNotification[]>([]);

  const push = useCallback((n: Omit<SocketNotification, 'id' | 'timestamp'>) => {
    setNotifications(prev => [
      { ...n, id: makeId(), timestamp: new Date() },
      ...prev.slice(0, 19), // keep max 20
    ]);
  }, []);

  const dismissNotification = useCallback((id: string) => {
    setNotifications(prev => prev.filter(n => n.id !== id));
  }, []);

  const clearNotifications = useCallback(() => setNotifications([]), []);

  useEffect(() => {
    if (!isAuthenticated) {
      socketRef.current?.disconnect();
      socketRef.current = null;
      setConnected(false);
      return;
    }

    const token = getAccessToken();
    if (!token) return;

    const baseUrl = import.meta.env.VITE_BACKEND_URL || window.location.origin;
    const socket = io(`${baseUrl}/aura`, {
      path: '/socket.io',
      auth: { token },
      transports: ['websocket', 'polling'],
      reconnectionAttempts: 5,
      reconnectionDelay: 2000,
    });

    socket.on('connect', () => setConnected(true));
    socket.on('disconnect', () => setConnected(false));

    socket.on('workflow_complete', (data: any) => {
      push({
        type: 'workflow_complete',
        title: data.success ? 'Workflow Complete' : 'Workflow Failed',
        message: data.success
          ? `${(data.workflow_type || 'Workflow').replace(/_/g, ' ')} finished successfully.`
          : `${(data.workflow_type || 'Workflow').replace(/_/g, ' ')} failed: ${data.error || 'unknown error'}`,
        success: !!data.success,
        payload: data,
      });
    });

    socket.on('document_parsed', (data: any) => {
      const ok = data.status === 'success';
      push({
        type: 'document_parsed',
        title: ok ? 'Document Parsed' : 'Document Parse Failed',
        message: ok
          ? 'An ADERM document was parsed and added to the Evidence Vault.'
          : `Document parsing failed (ID: ${data.documentId || '?'}).`,
        success: ok,
        payload: data,
      });
    });

    socketRef.current = socket;

    return () => {
      socket.disconnect();
      socketRef.current = null;
      setConnected(false);
    };
  }, [isAuthenticated, push]);

  return (
    <SocketContext.Provider value={{ socket: socketRef.current, connected, notifications, dismissNotification, clearNotifications }}>
      {children}
    </SocketContext.Provider>
  );
}

export const useSocket = () => useContext(SocketContext);
