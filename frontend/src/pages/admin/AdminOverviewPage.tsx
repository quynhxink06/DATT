import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bot,
  Database,
  MessageSquare,
  MessagesSquare,
  RefreshCw,
  UserCheck,
  Users,
  Zap,
} from 'lucide-react';
import { apiClient, ApiError } from '../../api/client';
import { AdminShell } from '../../components/admin/AdminShell';
import { useToast } from '../../contexts/ToastContext';
import { AdminOverview } from '../../types/api';
import { formatNumberVi, isVertexConfigured } from '../../utils/format';

export const AdminOverviewPage: React.FC = () => {
  const { showToast } = useToast();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);

  const fetchOverview = useCallback(
    async (silent = false) => {
      if (silent) {
        setIsRefreshing(true);
      } else {
        setIsLoading(true);
      }
      try {
        const data = await apiClient.getAdminOverview();
        setOverview(data);
      } catch (err) {
        if (err instanceof ApiError && err.status !== 401) {
          showToast(err.message, 'error');
        }
      } finally {
        setIsLoading(false);
        setIsRefreshing(false);
      }
    },
    [showToast]
  );

  useEffect(() => {
    void fetchOverview(false);
  }, [fetchOverview]);

  const vertexReady = overview ? isVertexConfigured(overview.vertex_ai) : false;
  const activeRate =
    overview && overview.users > 0
      ? ((overview.active_users / overview.users) * 100).toFixed(1)
      : '0.0';
  const avgMsgPerConv =
    overview && overview.conversations > 0
      ? (overview.messages / Math.max(overview.conversations, 1)).toFixed(1)
      : '0.0';

  return (
    <AdminShell>
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div>
          <h1
            className="text-xl sm:text-2xl font-bold tracking-tight"
            style={{ color: 'var(--text-primary)' }}
          >
            Tổng quan hệ thống
          </h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Giám sát hoạt động tư vấn học vụ, kho vector Qdrant &amp; kết nối Google Cloud Vertex AI
          </p>
        </div>

        <button
          type="button"
          disabled={isLoading || isRefreshing}
          onClick={() => void fetchOverview(true)}
          className="inline-flex items-center justify-center gap-2 h-10 px-4 rounded-[10px] text-sm font-medium transition-colors self-start sm:self-auto disabled:opacity-60"
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-strong)',
            color: 'var(--text-primary)',
          }}
        >
          <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
          <span>Làm mới dữ liệu</span>
        </button>
      </div>

      {/* Mock Mode Warning Banner */}
      {!isLoading && overview && !vertexReady && (
        <div
          role="status"
          className="mb-6 rounded-[12px] p-4 flex items-start gap-3 text-sm"
          style={{
            backgroundColor: 'var(--status-warning-bg)',
            border: '1px solid var(--status-warning-border)',
            color: 'var(--status-warning-text)',
          }}
        >
          <Zap className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">
              Vertex AI đang ở Chế độ chạy thử (Mock Fallback — Chưa gắn Key)
            </p>
            <p className="mt-0.5 text-xs sm:text-[13px] opacity-95 leading-relaxed">
              Truy xuất ngữ nghĩa Qdrant Hybrid BGE-M3 ({formatNumberVi(overview.qdrant_points)}{' '}
              đoạn văn bản) đang hoạt động thật 100%. Khi cập nhật khóa Vertex AI vào{' '}
              <code className="font-mono">.env</code> và khởi động lại <code className="font-mono">rag-api</code>,
              hệ thống sẽ tự động chuyển sang Gemini sinh câu trả lời tự nhiên.
            </p>
          </div>
        </div>
      )}

      {/* 6 KPI Cards */}
      {isLoading || !overview ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((idx) => (
            <div key={idx} className="h-[124px] rounded-[14px] tlu-skeleton" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {/* 1. Tổng người dùng */}
          <div
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center justify-between">
              <span
                className="text-xs font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                Tổng người dùng
              </span>
              <Users className="w-4 h-4" style={{ color: 'var(--text-tertiary)' }} />
            </div>
            <p
              className="mt-2.5 text-[28px] font-bold leading-none tlu-tabular-nums"
              style={{ color: 'var(--text-primary)' }}
            >
              {formatNumberVi(overview.users)}
            </p>
            <p className="mt-2.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
              {typeof overview.student_users === 'number' && typeof overview.admin_users === 'number'
                ? `${formatNumberVi(overview.student_users)} sinh viên · ${formatNumberVi(
                    overview.admin_users
                  )} quản trị viên`
                : 'Tài khoản đã đăng ký trên hệ thống'}
            </p>
          </div>

          {/* 2. Tài khoản hoạt động */}
          <div
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center justify-between">
              <span
                className="text-xs font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                Tài khoản hoạt động
              </span>
              <UserCheck className="w-4 h-4" style={{ color: 'var(--status-success-dot)' }} />
            </div>
            <div className="mt-2.5 flex items-baseline gap-2.5">
              <p
                className="text-[28px] font-bold leading-none tlu-tabular-nums"
                style={{ color: 'var(--text-primary)' }}
              >
                {formatNumberVi(overview.active_users)}
              </p>
              <span
                className="px-2 py-0.5 rounded-full text-xs font-semibold tlu-tabular-nums"
                style={{
                  backgroundColor: 'var(--status-success-bg)',
                  color: 'var(--status-success-text)',
                  border: '1px solid var(--status-success-border)',
                }}
              >
                {activeRate}%
              </span>
            </div>
            <p className="mt-2.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
              Trạng thái kích hoạt hợp lệ (is_active = true)
            </p>
          </div>

          {/* 3. Tổng cuộc trò chuyện */}
          <div
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center justify-between">
              <span
                className="text-xs font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                Tổng cuộc trò chuyện
              </span>
              <MessagesSquare className="w-4 h-4" style={{ color: 'var(--text-link)' }} />
            </div>
            <p
              className="mt-2.5 text-[28px] font-bold leading-none tlu-tabular-nums"
              style={{ color: 'var(--text-primary)' }}
            >
              {formatNumberVi(overview.conversations)}
            </p>
            <p className="mt-2.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
              Tổng số phiên tư vấn học vụ đã lưu
            </p>
          </div>

          {/* 4. Tổng lượt tin nhắn */}
          <div
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center justify-between">
              <span
                className="text-xs font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                Tổng lượt tin nhắn
              </span>
              <MessageSquare className="w-4 h-4" style={{ color: 'var(--brand-primary)' }} />
            </div>
            <p
              className="mt-2.5 text-[28px] font-bold leading-none tlu-tabular-nums"
              style={{ color: 'var(--text-primary)' }}
            >
              {formatNumberVi(overview.messages)}
            </p>
            <p className="mt-2.5 text-xs tlu-tabular-nums" style={{ color: 'var(--text-secondary)' }}>
              Trung bình ~{avgMsgPerConv} tin nhắn / cuộc trò chuyện
            </p>
          </div>

          {/* 5. Đoạn văn bản Qdrant */}
          <div
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center justify-between">
              <span
                className="text-xs font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                Vector Qdrant
              </span>
              <Database className="w-4 h-4" style={{ color: 'var(--text-link)' }} />
            </div>
            <p
              className="mt-2.5 text-[28px] font-bold leading-none tlu-tabular-nums"
              style={{ color: 'var(--text-primary)' }}
            >
              {formatNumberVi(overview.qdrant_points)}
            </p>
            {overview.qdrant_points > 0 ? (
              <p className="mt-2.5 text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
                Collection: {overview.qdrant_details?.collection || 'thanglong_hoc_vu'}
              </p>
            ) : (
              <p
                className="mt-2.5 text-xs font-medium"
                style={{ color: 'var(--status-warning-text)' }}
              >
                Chưa nạp dữ liệu ingest vào Qdrant
              </p>
            )}
          </div>

          {/* 6. Trạng thái Vertex AI */}
          <div
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center justify-between">
              <span
                className="text-xs font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                Vertex AI LLM
              </span>
              <Bot className="w-4 h-4" style={{ color: 'var(--text-tertiary)' }} />
            </div>

            <div className="mt-3">
              {vertexReady ? (
                <span
                  className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold"
                  style={{
                    backgroundColor: 'var(--status-success-bg)',
                    color: 'var(--status-success-text)',
                    border: '1px solid var(--status-success-border)',
                  }}
                >
                  <span
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: 'var(--status-success-dot)' }}
                  />
                  <span>Đã kết nối Vertex AI</span>
                </span>
              ) : (
                <span
                  className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold"
                  style={{
                    backgroundColor: 'var(--status-warning-bg)',
                    color: 'var(--status-warning-text)',
                    border: '1px solid var(--status-warning-border)',
                  }}
                >
                  <span
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: 'var(--status-warning-dot)' }}
                  />
                  <span>Chế độ Mock (Chưa gắn Key)</span>
                </span>
              )}
            </div>

            <p className="mt-2.5 text-xs leading-snug" style={{ color: 'var(--text-secondary)' }}>
              {vertexReady
                ? `Model: ${overview.vertex_ai_details?.model || 'gemini-2.5-flash'} (${
                    overview.vertex_ai_details?.location || 'asia-southeast1'
                  })`
                : 'Truy xuất Qdrant hoạt động thật; câu trả lời đang tổng hợp bằng bộ mô phỏng.'}
            </p>
          </div>
        </div>
      )}

      {/* Bottom Panels: Quick Shortcuts & Infrastructure Details */}
      {!isLoading && overview && (
        <div className="mt-6 grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Quick Admin Shortcuts */}
          <section
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <h2 className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
              Lối tắt nghiệp vụ Quản trị
            </h2>
            <p className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
              Truy cập nhanh các tác vụ điều hành người dùng và kiểm định chất lượng tư vấn
            </p>

            <div className="mt-4 space-y-2.5">
              <Link
                to="/admin/users"
                className="flex items-center justify-between p-3.5 rounded-[10px] transition-colors hover:bg-[var(--bg-surface-hover)]"
                style={{
                  backgroundColor: 'var(--bg-surface-subtle)',
                  border: '1px solid var(--border-default)',
                }}
              >
                <div>
                  <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                    Quản lý &amp; phân quyền Người dùng
                  </p>
                  <p className="text-xs mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                    Tra cứu sinh viên theo mã SV, cấp quyền Admin hoặc tạm khóa tài khoản
                  </p>
                </div>
                <ArrowRight className="w-4 h-4 shrink-0" style={{ color: 'var(--brand-primary)' }} />
              </Link>

              <Link
                to="/admin/conversations"
                className="flex items-center justify-between p-3.5 rounded-[10px] transition-colors hover:bg-[var(--bg-surface-hover)]"
                style={{
                  backgroundColor: 'var(--bg-surface-subtle)',
                  border: '1px solid var(--border-default)',
                }}
              >
                <div>
                  <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                    Giám sát &amp; đối chiếu Hội thoại RAG
                  </p>
                  <p className="text-xs mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                    Xem chi tiết câu hỏi, bộ lọc học vụ và nguồn văn bản AI đã trích dẫn
                  </p>
                </div>
                <ArrowRight className="w-4 h-4 shrink-0" style={{ color: 'var(--brand-primary)' }} />
              </Link>
            </div>
          </section>

          {/* RAG Infrastructure Health */}
          <section
            className="rounded-[14px] p-5 shadow-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4" style={{ color: 'var(--brand-primary)' }} />
              <h2 className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
                Trạng thái Hạ tầng RAG
              </h2>
            </div>
            <p className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
              Thông số kết nối thực tế từ dịch vụ Backend FastAPI
            </p>

            <dl className="mt-4 divide-y divide-[var(--border-subtle)] text-xs">
              <div className="py-2.5 flex items-center justify-between gap-2">
                <dt style={{ color: 'var(--text-secondary)' }}>Kết nối Qdrant Hybrid RRF</dt>
                <dd className="font-semibold" style={{ color: 'var(--status-success-text)' }}>
                  {overview.qdrant_details?.connected === false ? 'Mất kết nối' : 'Hoạt động ổn định'}
                </dd>
              </div>
              <div className="py-2.5 flex items-center justify-between gap-2">
                <dt style={{ color: 'var(--text-secondary)' }}>Tên Collection</dt>
                <dd className="font-mono" style={{ color: 'var(--text-primary)' }}>
                  {overview.qdrant_details?.collection || 'thanglong_hoc_vu'}
                </dd>
              </div>
              <div className="py-2.5 flex items-center justify-between gap-2">
                <dt style={{ color: 'var(--text-secondary)' }}>Mô hình LLM cấu hình</dt>
                <dd className="font-mono" style={{ color: 'var(--text-primary)' }}>
                  {overview.vertex_ai_details?.model || 'gemini-2.5-flash'}
                </dd>
              </div>
              <div className="py-2.5 flex items-center justify-between gap-2">
                <dt style={{ color: 'var(--text-secondary)' }}>Phương thức xác thực Vertex AI</dt>
                <dd className="font-mono" style={{ color: 'var(--text-primary)' }}>
                  {overview.vertex_ai_details?.auth_method || (vertexReady ? 'configured' : 'mock_fallback')}
                </dd>
              </div>
            </dl>
          </section>
        </div>
      )}
    </AdminShell>
  );
};
