import React, { useState } from 'react';
import { X, Zap } from 'lucide-react';

interface MockVertexBannerProps {
  visible: boolean;
}

const SESSION_DISMISS_KEY = 'tlu_hide_mock_banner';

export const MockVertexBanner: React.FC<MockVertexBannerProps> = ({ visible }) => {
  const [dismissed, setDismissed] = useState<boolean>(() => {
    try {
      return sessionStorage.getItem(SESSION_DISMISS_KEY) === '1';
    } catch {
      return false;
    }
  });

  if (!visible || dismissed) return null;

  const handleDismiss = () => {
    setDismissed(true);
    try {
      sessionStorage.setItem(SESSION_DISMISS_KEY, '1');
    } catch {
      // ignore
    }
  };

  return (
    <div className="px-4 pt-2.5">
      <div
        role="status"
        className="max-w-[820px] mx-auto rounded-[10px] px-3.5 py-2.5 flex items-start justify-between gap-3 text-xs sm:text-[13px] leading-snug"
        style={{
          backgroundColor: 'var(--status-warning-bg)',
          border: '1px solid var(--status-warning-border)',
          color: 'var(--status-warning-text)',
        }}
      >
        <div className="flex items-start gap-2">
          <Zap className="w-4 h-4 mt-0.5 shrink-0" />
          <p>
            <strong className="font-semibold">Chế độ chạy thử nghiệm (Mock LLM):</strong> Các thẻ
            văn bản trích dẫn bên dưới được truy xuất{' '}
            <strong className="font-semibold">thật 100% từ kho dữ liệu Qdrant ĐH Thăng Long</strong>
            , nhưng phần tóm tắt hội thoại đang chạy ở chế độ mô phỏng do chưa gắn khóa Vertex AI.
          </p>
        </div>
        <button
          type="button"
          onClick={handleDismiss}
          aria-label="Ẩn thông báo chế độ chạy thử trong phiên này"
          className="inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium shrink-0 hover:opacity-80 transition-opacity"
        >
          <X className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Ẩn</span>
        </button>
      </div>
    </div>
  );
};
