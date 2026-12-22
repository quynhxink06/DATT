import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Eye,
  RotateCcw,
  Search,
  Trash2,
  X,
} from 'lucide-react';
import { apiClient, ApiError } from '../../api/client';
import { AdminShell } from '../../components/admin/AdminShell';
import { CitationCard } from '../../components/chat/CitationCard';
import { MarkdownAnswerRenderer } from '../../components/chat/MarkdownAnswerRenderer';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { useToast } from '../../contexts/ToastContext';
import {
  AcademicFilters,
  AdminConversationItem,
  ChatMessage,
  UserProfile,
} from '../../types/api';
import {
  describeActiveFilters,
  formatDateTimeFull,
  formatNumberVi,
  formatRelativeTimeVi,
  isMockMode,
} from '../../utils/format';

function resolveConvUser(item: AdminConversationItem): {
  fullName: string;
  email: string;
  studentCode: string | null;
} {
  return {
    fullName: item.user_full_name || item.user?.full_name || 'Người dùng',
    email: item.user_email || item.user?.email || '',
    studentCode: item.user_student_code ?? item.user?.student_code ?? null,
  };
}

export const AdminConversationsPage: React.FC = () => {
  const { showToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialUserId = searchParams.get('user_id') || '';

  const [conversations, setConversations] = useState<AdminConversationItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [page, setPage] = useState<number>(1);
  const [totalPages, setTotalPages] = useState<number>(1);
  const pageSize = 20;

  const [searchInput, setSearchInput] = useState<string>('');
  const [debouncedQuery, setDebouncedQuery] = useState<string>('');
  const [selectedUserId, setSelectedUserId] = useState<string>(initialUserId);
  const [userOptions, setUserOptions] = useState<UserProfile[]>([]);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isFetching, setIsFetching] = useState<boolean>(false);

  // Slide-over Drawer (540px) state
  const [drawerConv, setDrawerConv] = useState<AdminConversationItem | null>(null);
  const [drawerMessages, setDrawerMessages] = useState<ChatMessage[]>([]);
  const [isLoadingDrawer, setIsLoadingDrawer] = useState<boolean>(false);

  // Delete Confirm state
  const [convToDelete, setConvToDelete] = useState<AdminConversationItem | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);

  // Đồng bộ URL query ?user_id=...
  useEffect(() => {
    const uid = searchParams.get('user_id') || '';
    if (uid !== selectedUserId) {
      setSelectedUserId(uid);
      setPage(1);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  // Nạp danh sách user cho dropdown lọc theo người dùng
  useEffect(() => {
    apiClient
      .listAdminUsers({ page: 1, page_size: 100 })
      .then((res) => setUserOptions(res.items || []))
      .catch(() => {
        // ignore
      });
  }, []);

  // Debounce tìm kiếm 300ms
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadConversations = useCallback(async () => {
    setIsFetching(true);
    try {
      const res = await apiClient.listAdminConversations({
        user_id: selectedUserId || undefined,
        q: debouncedQuery || undefined,
        page,
        page_size: pageSize,
      });
      setConversations(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(Math.max(1, res.total_pages || 1));
    } catch (err) {
      if (err instanceof ApiError && err.status !== 401) {
        showToast(err.message, 'error');
      }
    } finally {
      setIsLoading(false);
      setIsFetching(false);
    }
  }, [debouncedQuery, page, selectedUserId, showToast]);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  const handleUserFilterChange = (uid: string) => {
    setSelectedUserId(uid);
    setPage(1);
    if (uid) {
      setSearchParams({ user_id: uid }, { replace: true });
    } else {
      setSearchParams({}, { replace: true });
    }
  };

  const handleResetFilters = () => {
    setSearchInput('');
    setDebouncedQuery('');
    handleUserFilterChange('');
  };

  const openConversationDrawer = useCallback(
    async (conv: AdminConversationItem) => {
      setDrawerConv(conv);
      setDrawerMessages([]);
      setIsLoadingDrawer(true);
      try {
        const res = await apiClient.getAdminConversationMessages(conv.id);
        setDrawerMessages(res.messages || []);
        if (res.conversation) {
          setDrawerConv((prev) => ({ ...prev, ...res.conversation }));
        }
      } catch (err) {
        showToast(
          err instanceof ApiError ? err.message : 'Không thể tải chi tiết hội thoại.',
          'error'
        );
      } finally {
        setIsLoadingDrawer(false);
      }
    },
    [showToast]
  );

  // Đóng Drawer bằng phím Esc
  useEffect(() => {
    if (!drawerConv || convToDelete) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setDrawerConv(null);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [drawerConv, convToDelete]);

  const handleConfirmDelete = async () => {
    if (!convToDelete) return;
    setIsDeleting(true);
    try {
      await apiClient.deleteAdminConversation(convToDelete.id);
      showToast('Đã xóa cuộc trò chuyện khỏi hệ thống.', 'success');
      if (drawerConv?.id === convToDelete.id) {
        setDrawerConv(null);
      }
      setConvToDelete(null);
      void loadConversations();
    } catch (err) {
      showToast(
        err instanceof ApiError ? err.message : 'Không thể xóa cuộc trò chuyện.',
        'error'
      );
    } finally {
      setIsDeleting(false);
    }
  };

  const hasFilters = Boolean(debouncedQuery || selectedUserId);

  return (
    <AdminShell>
      {/* Header */}
      <div className="mb-6">
        <h1
          className="text-xl sm:text-2xl font-bold tracking-tight"
          style={{ color: 'var(--text-primary)' }}
        >
          Quản lý cuộc trò chuyện
        </h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          Giám sát lịch sử hỏi đáp học vụ toàn trường và kiểm định độ chính xác nguồn văn bản trích
          dẫn RAG
        </p>
      </div>

      {/* Filter Toolbar */}
      <div
        className="rounded-[14px] p-4 mb-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3 shadow-xs"
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border-default)',
        }}
      >
        <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-2.5 flex-1">
          <div className="relative flex-1 min-w-[240px]">
            <Search
              className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              style={{ color: 'var(--text-tertiary)' }}
            />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Tìm tiêu đề hội thoại, tên hoặc email sinh viên..."
              aria-label="Tìm kiếm cuộc trò chuyện"
              className="w-full h-10 pl-9 pr-3 rounded-[10px] text-[16px] sm:text-sm"
              style={{
                backgroundColor: 'var(--bg-surface-subtle)',
                border: '1px solid var(--border-default)',
                color: 'var(--text-primary)',
              }}
            />
          </div>

          <select
            aria-label="Lọc theo người dùng"
            value={selectedUserId}
            onChange={(e) => handleUserFilterChange(e.target.value)}
            className="h-10 px-3 rounded-[10px] text-sm font-medium max-w-full sm:max-w-[280px]"
            style={{
              backgroundColor: selectedUserId
                ? 'var(--brand-primary-soft)'
                : 'var(--bg-surface-subtle)',
              border: `1px solid ${
                selectedUserId ? 'var(--brand-primary-border)' : 'var(--border-default)'
              }`,
              color: selectedUserId ? 'var(--brand-primary)' : 'var(--text-primary)',
            }}
          >
            <option value="">Tất cả sinh viên / người dùng</option>
            {userOptions.map((u) => (
              <option key={u.id} value={u.id}>
                {u.full_name} {u.student_code ? `(${u.student_code})` : ''} — {u.email}
              </option>
            ))}
          </select>

          {hasFilters && (
            <button
              type="button"
              onClick={handleResetFilters}
              className="inline-flex items-center justify-center gap-1.5 h-10 px-3 rounded-[10px] text-xs font-semibold"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-strong)',
                color: 'var(--text-secondary)',
              }}
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Xóa lọc</span>
            </button>
          )}
        </div>

        <p
          className="text-xs font-medium tlu-tabular-nums shrink-0"
          style={{ color: 'var(--text-secondary)' }}
        >
          Hiển thị {formatNumberVi(conversations.length)} / {formatNumberVi(total)} hội thoại
        </p>
      </div>

      {/* Desktop Table (>= 768px) */}
      <div
        className="hidden md:block rounded-[14px] overflow-hidden shadow-xs"
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border-default)',
        }}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr
                className="text-left text-xs font-semibold uppercase tracking-wider"
                style={{
                  backgroundColor: 'var(--bg-surface-subtle)',
                  color: 'var(--text-secondary)',
                  borderBottom: '1px solid var(--border-default)',
                }}
              >
                <th className="py-3 px-4 w-[36%]">Tiêu đề cuộc trò chuyện</th>
                <th className="py-3 px-3 w-[26%]">Sinh viên / Người tạo</th>
                <th className="py-3 px-3 w-[10%] text-center">Tin nhắn</th>
                <th className="py-3 px-3 w-[14%]">Cập nhật cuối</th>
                <th className="py-3 px-4 w-[14%] text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody
              className={`divide-y divide-[var(--border-subtle)] transition-opacity ${
                isFetching && !isLoading ? 'opacity-55' : 'opacity-100'
              }`}
            >
              {isLoading ? (
                [1, 2, 3, 4, 5, 6].map((row) => (
                  <tr key={row}>
                    <td colSpan={5} className="p-3">
                      <div className="h-10 rounded-lg tlu-skeleton" />
                    </td>
                  </tr>
                ))
              ) : conversations.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 px-4 text-center">
                    <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                      Không tìm thấy kết quả phù hợp
                    </p>
                    <p className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                      Không có cuộc trò chuyện nào khớp với điều kiện lọc hiện tại.
                    </p>
                    {hasFilters && (
                      <button
                        type="button"
                        onClick={handleResetFilters}
                        className="mt-3 px-3.5 py-1.5 rounded-lg text-xs font-semibold"
                        style={{
                          backgroundColor: 'var(--brand-primary-soft)',
                          color: 'var(--brand-primary)',
                          border: '1px solid var(--brand-primary-border)',
                        }}
                      >
                        Xóa bộ lọc tìm kiếm
                      </button>
                    )}
                  </td>
                </tr>
              ) : (
                conversations.map((item) => {
                  const u = resolveConvUser(item);
                  const isSelected = drawerConv?.id === item.id;

                  return (
                    <tr
                      key={item.id}
                      onClick={() => void openConversationDrawer(item)}
                      className="cursor-pointer transition-colors hover:bg-[var(--bg-surface-hover)]"
                      style={
                        isSelected
                          ? { backgroundColor: 'var(--bg-surface-active)' }
                          : undefined
                      }
                    >
                      <td className="py-3 px-4">
                        <p
                          className="font-semibold line-clamp-1"
                          style={{ color: 'var(--text-primary)' }}
                          title={item.title}
                        >
                          {item.title}
                        </p>
                        <p
                          className="text-[11px] font-mono mt-0.5"
                          style={{ color: 'var(--text-tertiary)' }}
                        >
                          #{item.id.slice(0, 8)}
                        </p>
                      </td>

                      <td className="py-3 px-3">
                        <div className="flex items-center gap-1.5">
                          <span
                            className="font-medium truncate"
                            style={{ color: 'var(--text-primary)' }}
                          >
                            {u.fullName}
                          </span>
                          {u.studentCode && (
                            <span
                              className="px-1.5 py-0.5 rounded text-[11px] font-mono shrink-0"
                              style={{
                                backgroundColor: 'var(--bg-surface-subtle)',
                                color: 'var(--text-secondary)',
                                border: '1px solid var(--border-default)',
                              }}
                            >
                              {u.studentCode}
                            </span>
                          )}
                        </div>
                        {u.email && (
                          <p
                            className="text-xs truncate"
                            style={{ color: 'var(--text-secondary)' }}
                          >
                            {u.email}
                          </p>
                        )}
                      </td>

                      <td className="py-3 px-3 text-center">
                        <span
                          className="inline-flex items-center justify-center min-w-[28px] px-2 py-0.5 rounded-full text-xs font-semibold tlu-tabular-nums"
                          style={{
                            backgroundColor: 'var(--bg-surface-subtle)',
                            color: 'var(--text-primary)',
                            border: '1px solid var(--border-default)',
                          }}
                        >
                          {item.message_count ?? 0}
                        </span>
                      </td>

                      <td
                        className="py-3 px-3 text-xs tlu-tabular-nums"
                        style={{ color: 'var(--text-secondary)' }}
                        title={formatDateTimeFull(item.updated_at || item.created_at)}
                      >
                        {formatRelativeTimeVi(item.updated_at || item.created_at)}
                      </td>

                      <td
                        className="py-3 px-4 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => void openConversationDrawer(item)}
                            className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg text-xs font-medium transition-colors"
                            style={{
                              backgroundColor: 'var(--bg-surface-subtle)',
                              color: 'var(--text-primary)',
                              border: '1px solid var(--border-default)',
                            }}
                          >
                            <Eye className="w-3.5 h-3.5" />
                            <span>Xem chi tiết</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => setConvToDelete(item)}
                            aria-label={`Xóa hội thoại ${item.title}`}
                            className="w-8 h-8 rounded-lg inline-flex items-center justify-center transition-colors hover:bg-[var(--status-danger-bg)]"
                            style={{ color: 'var(--status-danger-text)' }}
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Mobile Conversation Cards (< 768px) */}
      <div className="md:hidden space-y-3">
        {isLoading ? (
          [1, 2, 3].map((n) => <div key={n} className="h-32 rounded-[14px] tlu-skeleton" />)
        ) : conversations.length === 0 ? (
          <div
            className="rounded-[14px] p-6 text-center"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
            }}
          >
            <p className="text-sm font-semibold">Không tìm thấy kết quả phù hợp</p>
            {hasFilters && (
              <button
                type="button"
                onClick={handleResetFilters}
                className="mt-3 px-3.5 py-2 rounded-lg text-xs font-semibold"
                style={{
                  backgroundColor: 'var(--brand-primary-soft)',
                  color: 'var(--brand-primary)',
                }}
              >
                Xóa bộ lọc tìm kiếm
              </button>
            )}
          </div>
        ) : (
          conversations.map((item) => {
            const u = resolveConvUser(item);
            return (
              <div
                key={item.id}
                onClick={() => void openConversationDrawer(item)}
                className="rounded-[14px] p-4 space-y-2.5 shadow-xs cursor-pointer"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-default)',
                }}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-bold line-clamp-2">{item.title}</p>
                  <span
                    className="px-2 py-0.5 rounded-full text-[11px] font-semibold shrink-0 tlu-tabular-nums"
                    style={{
                      backgroundColor: 'var(--bg-surface-subtle)',
                      color: 'var(--text-primary)',
                    }}
                  >
                    {item.message_count ?? 0} tin
                  </span>
                </div>
                <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {u.fullName} {u.studentCode ? `· ${u.studentCode}` : ''}
                </p>
                <div
                  className="pt-2 flex items-center justify-between text-xs"
                  style={{ borderTop: '1px solid var(--border-subtle)' }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <span style={{ color: 'var(--text-tertiary)' }}>
                    {formatRelativeTimeVi(item.updated_at || item.created_at)}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void openConversationDrawer(item)}
                      className="px-3 h-8 rounded-lg font-medium"
                      style={{
                        backgroundColor: 'var(--bg-surface-subtle)',
                        border: '1px solid var(--border-default)',
                      }}
                    >
                      Xem chi tiết
                    </button>
                    <button
                      type="button"
                      onClick={() => setConvToDelete(item)}
                      aria-label={`Xóa ${item.title}`}
                      className="w-8 h-8 rounded-lg flex items-center justify-center"
                      style={{
                        backgroundColor: 'var(--status-danger-bg)',
                        color: 'var(--status-danger-text)',
                      }}
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="mt-4 flex items-center justify-between text-xs">
          <span className="tlu-tabular-nums" style={{ color: 'var(--text-secondary)' }}>
            Trang {page} / {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 h-9 px-3 rounded-lg font-medium disabled:opacity-40"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-default)',
              }}
            >
              <ChevronLeft className="w-4 h-4" />
              <span>Trước</span>
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 h-9 px-3 rounded-lg font-medium disabled:opacity-40"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-default)',
              }}
            >
              <span>Sau</span>
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Slide-over Audit Drawer (540px on Desktop, 100vw on Mobile) */}
      {drawerConv && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Chi tiết lịch sử hội thoại"
          className="fixed inset-0 flex justify-end"
          style={{
            zIndex: 'var(--z-drawer)',
            backgroundColor: 'var(--bg-overlay)',
          }}
          onClick={() => setDrawerConv(null)}
        >
          <aside
            className="w-screen sm:w-[540px] max-w-full h-[100dvh] flex flex-col shadow-lg"
            style={{
              backgroundColor: 'var(--bg-surface-raised)',
              borderLeft: '1px solid var(--border-default)',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            {/* Fixed Drawer Header */}
            <div
              className="px-5 py-4 flex items-start justify-between gap-3 shrink-0"
              style={{ borderBottom: '1px solid var(--border-default)' }}
            >
              <div className="min-w-0">
                <h2
                  className="text-base font-bold leading-snug line-clamp-2"
                  style={{ color: 'var(--text-primary)' }}
                >
                  {drawerConv.title}
                </h2>
                {(() => {
                  const u = resolveConvUser(drawerConv);
                  return (
                    <p
                      className="mt-1 text-xs truncate"
                      style={{ color: 'var(--text-secondary)' }}
                    >
                      {u.fullName}
                      {u.studentCode ? ` · ${u.studentCode}` : ''}
                      {u.email ? ` · ${u.email}` : ''}
                    </p>
                  );
                })()}
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => setConvToDelete(drawerConv)}
                  aria-label="Xóa hội thoại này"
                  className="inline-flex items-center gap-1 h-9 px-2.5 rounded-lg text-xs font-semibold transition-colors"
                  style={{
                    backgroundColor: 'var(--status-danger-bg)',
                    color: 'var(--status-danger-text)',
                    border: '1px solid var(--status-danger-border)',
                  }}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Xóa</span>
                </button>
                <button
                  type="button"
                  onClick={() => setDrawerConv(null)}
                  aria-label="Đóng chi tiết hội thoại"
                  className="w-9 h-9 rounded-lg flex items-center justify-center hover:bg-[var(--bg-surface-subtle)]"
                  style={{ color: 'var(--text-secondary)' }}
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Scrollable Read-only Audit Body */}
            <div
              className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-5"
              style={{ backgroundColor: 'var(--bg-app)' }}
            >
              {isLoadingDrawer ? (
                <div className="space-y-4">
                  <div className="h-14 w-3/4 ml-auto rounded-2xl tlu-skeleton" />
                  <div className="h-32 w-full rounded-2xl tlu-skeleton" />
                  <div className="h-24 w-full rounded-xl tlu-skeleton" />
                </div>
              ) : drawerMessages.length === 0 ? (
                <div className="py-12 text-center">
                  <p className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Cuộc trò chuyện này chưa có tin nhắn nào.
                  </p>
                </div>
              ) : (
                drawerMessages.map((msg) => {
                  if (msg.role === 'user') {
                    const msgFilters: AcademicFilters = {
                      topic_slug: (msg.filters?.topic_slug as string) || null,
                      academic_year: (msg.filters?.academic_year as string) || null,
                      cohort: (msg.filters?.cohort as string) || null,
                      year:
                        typeof msg.filters?.year === 'number'
                          ? (msg.filters.year as number)
                          : null,
                      min_year:
                        typeof msg.filters?.min_year === 'number'
                          ? (msg.filters.min_year as number)
                          : null,
                    };
                    const filterChips = describeActiveFilters(msgFilters);

                    return (
                      <div key={msg.id} className="flex flex-col items-end">
                        <div
                          className="max-w-[88%] px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-wrap break-words"
                          style={{
                            backgroundColor: 'var(--bg-bubble-user)',
                            color: 'var(--text-bubble-user)',
                            borderRadius: '14px 14px 4px 14px',
                          }}
                        >
                          {msg.content}
                        </div>
                        <div className="mt-1 flex flex-wrap items-center justify-end gap-1.5">
                          {filterChips.map((c) => (
                            <span
                              key={c.key}
                              className="px-1.5 py-0.5 rounded text-[10.5px] font-medium"
                              style={{
                                backgroundColor: 'var(--brand-primary-soft)',
                                color: 'var(--brand-primary)',
                              }}
                            >
                              {c.label}
                            </span>
                          ))}
                          {msg.created_at && (
                            <span
                              className="text-[11px]"
                              style={{ color: 'var(--text-tertiary)' }}
                            >
                              {formatDateTimeFull(msg.created_at)}
                            </span>
                          )}
                        </div>
                      </div>
                    );
                  }

                  const citations = msg.citations || [];
                  const msgMock = isMockMode(msg.mode) || isMockMode(msg.model_used);

                  return (
                    <div key={msg.id} className="space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className="text-xs font-bold"
                            style={{ color: 'var(--text-primary)' }}
                          >
                            Trợ lý Học vụ AI
                          </span>
                          <span
                            className="px-2 py-0.5 rounded-full text-[10.5px] font-semibold"
                            style={
                              msgMock
                                ? {
                                    backgroundColor: 'var(--status-warning-bg)',
                                    color: 'var(--status-warning-text)',
                                    border: '1px solid var(--status-warning-border)',
                                  }
                                : {
                                    backgroundColor: 'var(--status-success-bg)',
                                    color: 'var(--status-success-text)',
                                    border: '1px solid var(--status-success-border)',
                                  }
                            }
                          >
                            {msgMock ? 'Mock Mode' : 'Vertex AI'}
                          </span>
                        </div>
                        {msg.created_at && (
                          <span
                            className="text-[11px]"
                            style={{ color: 'var(--text-tertiary)' }}
                          >
                            {formatDateTimeFull(msg.created_at)}
                          </span>
                        )}
                      </div>

                      <div
                        className="rounded-[12px] p-4 shadow-xs"
                        style={{
                          backgroundColor: 'var(--bg-surface)',
                          border: '1px solid var(--border-default)',
                        }}
                      >
                        <MarkdownAnswerRenderer content={msg.content} />
                      </div>

                      {citations.length > 0 && (
                        <div className="space-y-2">
                          <div className="flex items-center gap-1.5">
                            <BookOpen
                              className="w-3.5 h-3.5"
                              style={{ color: 'var(--text-link)' }}
                            />
                            <span
                              className="text-[11px] font-bold uppercase tracking-wider"
                              style={{ color: 'var(--text-secondary)' }}
                            >
                              Nguồn trích dẫn ({citations.length})
                            </span>
                          </div>
                          <div className="space-y-2">
                            {citations.map((cit, idx) => (
                              <CitationCard
                                key={`${msg.id}-drawer-cit-${idx}`}
                                citation={cit}
                                fallbackIndex={idx + 1}
                                messageId={`drawer-${msg.id}`}
                                compact
                              />
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </aside>
        </div>
      )}

      {/* Delete Conversation Confirm Dialog */}
      <ConfirmDialog
        open={Boolean(convToDelete)}
        title="Xóa cuộc trò chuyện của người dùng?"
        description={
          convToDelete ? (
            <span>
              Bạn sắp xóa vĩnh viễn cuộc trò chuyện{' '}
              <strong style={{ color: 'var(--text-primary)' }}>
                “{convToDelete.title}”
              </strong>{' '}
              của{' '}
              <strong style={{ color: 'var(--text-primary)' }}>
                {resolveConvUser(convToDelete).fullName}
              </strong>
              . Hành động này không thể hoàn tác.
            </span>
          ) : null
        }
        cancelLabel="Hủy bỏ"
        confirmLabel="Xóa vĩnh viễn"
        variant="danger"
        isSubmitting={isDeleting}
        onCancel={() => setConvToDelete(null)}
        onConfirm={() => void handleConfirmDelete()}
      />
    </AdminShell>
  );
};
