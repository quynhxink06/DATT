import React, { createContext, useCallback, useContext, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';

export type ToastVariant = 'success' | 'warning' | 'error' | 'info';

export interface ToastItem {
  id: string;
  variant: ToastVariant;
  message: string;
}

interface ToastContextValue {
  showToast: (message: string, variant?: ToastVariant) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message: string, variant: ToastVariant = 'info') => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, variant, message }]);
      window.setTimeout(() => {
        removeToast(id);
      }, 4500);
    },
    [removeToast]
  );

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div
        aria-live="polite"
        className="fixed top-4 right-4 flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)] pointer-events-none"
        style={{ zIndex: 'var(--z-toast)' }}
      >
        {toasts.map((toast) => {
          let bg = 'var(--bg-surface-raised)';
          let border = 'var(--border-default)';
          let textColor = 'var(--text-primary)';
          let Icon = Info;

          if (toast.variant === 'success') {
            bg = 'var(--status-success-bg)';
            border = 'var(--status-success-border)';
            textColor = 'var(--status-success-text)';
            Icon = CheckCircle2;
          } else if (toast.variant === 'warning') {
            bg = 'var(--status-warning-bg)';
            border = 'var(--status-warning-border)';
            textColor = 'var(--status-warning-text)';
            Icon = AlertTriangle;
          } else if (toast.variant === 'error') {
            bg = 'var(--status-danger-bg)';
            border = 'var(--status-danger-border)';
            textColor = 'var(--status-danger-text)';
            Icon = XCircle;
          }

          return (
            <div
              key={toast.id}
              role="status"
              className="pointer-events-auto flex items-start gap-2.5 px-3.5 py-3 rounded-[10px] shadow-md transition-all"
              style={{
                backgroundColor: bg,
                border: `1px solid ${border}`,
                color: textColor,
              }}
            >
              <Icon className="w-4 h-4 mt-0.5 shrink-0" />
              <p className="text-sm font-medium leading-snug flex-1">{toast.message}</p>
              <button
                type="button"
                onClick={() => removeToast(toast.id)}
                aria-label="Đóng thông báo"
                className="p-0.5 rounded hover:opacity-75 transition-opacity shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error('useToast phải được sử dụng bên trong ToastProvider.');
  }
  return ctx;
}
