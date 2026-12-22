import React, { useEffect, useRef } from 'react';
import { AlertTriangle, ShieldAlert } from 'lucide-react';

export interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: React.ReactNode;
  cancelLabel?: string;
  confirmLabel?: string;
  variant?: 'danger' | 'brand';
  isSubmitting?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  open,
  title,
  description,
  cancelLabel = 'Hủy bỏ',
  confirmLabel = 'Xác nhận',
  variant = 'danger',
  isSubmitting = false,
  onCancel,
  onConfirm,
}) => {
  const cancelBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!open) return;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    // Focus mặc định vào nút Hủy cho thao tác nhạy cảm để chống bấm nhầm Enter
    const timer = window.setTimeout(() => {
      cancelBtnRef.current?.focus();
    }, 30);

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isSubmitting) {
        onCancel();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.clearTimeout(timer);
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, isSubmitting, onCancel]);

  if (!open) return null;

  const isDanger = variant === 'danger';

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      className="fixed inset-0 flex items-center justify-center p-4"
      style={{
        zIndex: 'var(--z-modal)',
        backgroundColor: 'var(--bg-overlay)',
      }}
      onClick={() => {
        if (!isSubmitting) onCancel();
      }}
    >
      <div
        className="w-full max-w-[440px] rounded-[14px] p-6 shadow-lg transition-all"
        style={{
          backgroundColor: 'var(--bg-surface-raised)',
          border: '1px solid var(--border-default)',
          color: 'var(--text-primary)',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start gap-3.5">
          <div
            className="w-10 h-10 rounded-full flex items-center justify-center shrink-0"
            style={{
              backgroundColor: isDanger ? 'var(--status-danger-bg)' : 'var(--brand-primary-soft)',
              color: isDanger ? 'var(--status-danger-text)' : 'var(--brand-primary)',
              border: `1px solid ${
                isDanger ? 'var(--status-danger-border)' : 'var(--brand-primary-border)'
              }`,
            }}
          >
            {isDanger ? (
              <AlertTriangle className="w-5 h-5" />
            ) : (
              <ShieldAlert className="w-5 h-5" />
            )}
          </div>
          <div className="flex-1 min-w-0">
            <h3
              id="confirm-dialog-title"
              className="text-lg font-semibold leading-snug"
              style={{ color: 'var(--text-primary)' }}
            >
              {title}
            </h3>
            <div
              className="mt-2 text-sm leading-relaxed"
              style={{ color: 'var(--text-secondary)' }}
            >
              {description}
            </div>
          </div>
        </div>

        <div className="mt-6 flex items-center justify-end gap-2.5">
          <button
            ref={cancelBtnRef}
            type="button"
            disabled={isSubmitting}
            onClick={onCancel}
            className="px-4 h-10 rounded-[10px] text-sm font-medium transition-colors disabled:opacity-50"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-strong)',
              color: 'var(--text-primary)',
            }}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onConfirm}
            className="px-4 h-10 rounded-[10px] text-sm font-semibold text-white transition-colors disabled:opacity-60"
            style={{
              backgroundColor: isDanger ? 'var(--status-danger-solid)' : 'var(--brand-primary)',
            }}
          >
            {isSubmitting ? 'Đang xử lý...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};
