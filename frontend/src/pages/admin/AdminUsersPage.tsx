import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  Lock,
  MessageSquare,
  RotateCcw,
  Search,
  Shield,
  Trash2,
  Unlock,
} from 'lucide-react';
import { apiClient, ApiError } from '../../api/client';
import { AdminShell } from '../../components/admin/AdminShell';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { UserProfile, UserRole } from '../../types/api';
import {
  formatDateShort,
  formatDateTimeFull,
  formatNumberVi,
  getInitials,
} from '../../utils/format';

type PendingUserAction =
  | { type: 'toggle_role'; target: UserProfile; nextRole: UserRole }
  | { type: 'toggle_active'; target: UserProfile; nextActive: boolean }
  | { type: 'delete'; target: UserProfile };

const SELF_PROTECT_TOOLTIP =
  'Không thể tự khóa, hạ quyền hoặc xóa tài khoản đang đăng nhập.';

export const AdminUsersPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();

  const [users, setUsers] = useState<UserProfile[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [page, setPage] = useState<number>(1);
  const [totalPages, setTotalPages] = useState<number>(1);
  const pageSize = 20;

  const [searchInput, setSearchInput] = useState<string>('');
  const [debouncedQuery, setDebouncedQuery] = useState<string>('');
  const [roleFilter, setRoleFilter] = useState<string>('');
  const [activeFilter, setActiveFilter] = useState<string>('');

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isFetching, setIsFetching] = useState<boolean>(false);

  const [pendingAction, setPendingAction] = useState<PendingUserAction | null>(null);
  const [isSubmittingAction, setIsSubmittingAction] = useState<boolean>(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadUsers = useCallback(async () => {
    setIsFetching(true);
    try {
      const isActiveParam =
        activeFilter === 'true' ? true : activeFilter === 'false' ? false : null;
      const res = await apiClient.listAdminUsers({
        q: debouncedQuery || undefined,
        role: roleFilter || undefined,
        is_active: isActiveParam,
        page,
        page_size: pageSize,
      });
      setUsers(res.items || []);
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
  }, [activeFilter, debouncedQuery, page, roleFilter, showToast]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const handleResetFilters = () => {
    setSearchInput('');
    setDebouncedQuery('');
    setRoleFilter('');
    setActiveFilter('');
    setPage(1);
  };

  const handleConfirmPendingAction = async () => {
    if (!pendingAction) return;
    setIsSubmittingAction(true);

    try {
      if (pendingAction.type === 'toggle_role') {
        const updated = await apiClient.updateAdminUser(pendingAction.target.id, {
          role: pendingAction.nextRole,
        });
        setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
        showToast(
          `Đã cập nhật vai trò của ${updated.full_name} thành ${
            updated.role === 'admin' ? 'Quản trị viên' : 'Sinh viên'
          }.`,
          'success'
        );
      } else if (pendingAction.type === 'toggle_active') {
        const updated = await apiClient.updateAdminUser(pendingAction.target.id, {
          is_active: pendingAction.nextActive,
        });
        setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
        showToast(
          updated.is_active
            ? `Đã mở khóa tài khoản ${updated.full_name}.`
            : `Đã khóa tài khoản ${updated.full_name}.`,
          'success'
        );
      } else if (pendingAction.type === 'delete') {
        await apiClient.deleteAdminUser(pendingAction.target.id);
        showToast(`Đã xóa người dùng ${pendingAction.target.full_name}.`, 'success');
        void loadUsers();
      }
      setPendingAction(null);
    } catch (err) {
      showToast(
        err instanceof ApiError ? err.message : 'Không thể thực hiện thao tác.',
        'error'
      );
    } finally {
      setIsSubmittingAction(false);
    }
  };

  const hasFilters = Boolean(debouncedQuery || roleFilter || activeFilter);

  return (
    <AdminShell>
      {/* Page Title */}
      <div className="mb-6">
        <h1
          className="text-xl sm:text-2xl font-bold tracking-tight"
          style={{ color: 'var(--text-primary)' }}
        >
          Quản lý người dùng
        </h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          Tra cứu hồ sơ sinh viên, phân quyền quản trị và kiểm soát trạng thái truy cập hệ thống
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
              placeholder="Tìm theo họ tên, email hoặc mã sinh viên (VD: A45128)..."
              aria-label="Tìm kiếm người dùng"
              className="w-full h-10 pl-9 pr-3 rounded-[10px] text-[16px] sm:text-sm"
              style={{
                backgroundColor: 'var(--bg-surface-subtle)',
                border: '1px solid var(--border-default)',
                color: 'var(--text-primary)',
              }}
            />
          </div>

          <select
            aria-label="Lọc theo vai trò"
            value={roleFilter}
            onChange={(e) => {
              setRoleFilter(e.target.value);
              setPage(1);
            }}
            className="h-10 px-3 rounded-[10px] text-sm font-medium"
            style={{
              backgroundColor: 'var(--bg-surface-subtle)',
              border: '1px solid var(--border-default)',
              color: 'var(--text-primary)',
            }}
          >
            <option value="">Tất cả vai trò</option>
            <option value="student">Sinh viên (student)</option>
            <option value="admin">Quản trị viên (admin)</option>
          </select>

          <select
            aria-label="Lọc theo trạng thái tài khoản"
            value={activeFilter}
            onChange={(e) => {
              setActiveFilter(e.target.value);
              setPage(1);
            }}
            className="h-10 px-3 rounded-[10px] text-sm font-medium"
            style={{
              backgroundColor: 'var(--bg-surface-subtle)',
              border: '1px solid var(--border-default)',
              color: 'var(--text-primary)',
            }}
          >
            <option value="">Tất cả trạng thái</option>
            <option value="true">Đang hoạt động</option>
            <option value="false">Đã khóa</option>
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
          Hiển thị {formatNumberVi(users.length)} / {formatNumberVi(total)} người dùng
        </p>
      </div>

      {/* Desktop Data Table (>= 768px) */}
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
                <th className="py-3 px-4 w-[28%]">Người dùng</th>
                <th className="py-3 px-3 w-[12%]">Mã SV</th>
                <th className="py-3 px-3 w-[15%]">Vai trò</th>
                <th className="py-3 px-3 w-[15%]">Trạng thái</th>
                <th className="py-3 px-3 w-[12%]">Ngày tạo</th>
                <th className="py-3 px-4 w-[18%] text-right">Thao tác</th>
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
                    <td colSpan={6} className="p-3">
                      <div className="h-10 rounded-lg tlu-skeleton" />
                    </td>
                  </tr>
                ))
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 px-4 text-center">
                    <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                      Không tìm thấy kết quả phù hợp
                    </p>
                    <p className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                      Không có bản ghi nào khớp với từ khóa hoặc điều kiện lọc bạn đang chọn.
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
                users.map((row) => {
                  const isSelf = currentUser?.id === row.id;

                  return (
                    <tr
                      key={row.id}
                      className="transition-colors hover:bg-[var(--bg-surface-hover)]"
                    >
                      {/* Người dùng */}
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-3 min-w-0">
                          <div
                            className="w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold shrink-0"
                            style={{
                              backgroundColor: 'var(--brand-primary-soft)',
                              color: 'var(--brand-primary)',
                            }}
                          >
                            {getInitials(row.full_name)}
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span
                                className="font-semibold truncate"
                                style={{ color: 'var(--text-primary)' }}
                              >
                                {row.full_name}
                              </span>
                              {isSelf && (
                                <span
                                  className="px-1.5 py-0.5 rounded text-[10px] font-bold shrink-0"
                                  style={{
                                    backgroundColor: 'var(--status-info-bg)',
                                    color: 'var(--status-info-text)',
                                    border: '1px solid var(--status-info-border)',
                                  }}
                                >
                                  Bạn
                                </span>
                              )}
                            </div>
                            <p
                              className="text-xs truncate"
                              style={{ color: 'var(--text-secondary)' }}
                              title={row.email}
                            >
                              {row.email}
                            </p>
                          </div>
                        </div>
                      </td>

                      {/* Mã SV */}
                      <td className="py-3 px-3 font-mono text-xs">
                        {row.student_code ? (
                          <span style={{ color: 'var(--text-primary)' }}>{row.student_code}</span>
                        ) : (
                          <span style={{ color: 'var(--text-disabled)' }}>—</span>
                        )}
                      </td>

                      {/* Vai trò */}
                      <td className="py-3 px-3">
                        {row.role === 'admin' ? (
                          <span
                            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold"
                            style={{
                              backgroundColor: 'var(--brand-primary-soft)',
                              color: 'var(--brand-primary)',
                              border: '1px solid var(--brand-primary-border)',
                            }}
                          >
                            Quản trị viên
                          </span>
                        ) : (
                          <span
                            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium"
                            style={{
                              backgroundColor: 'var(--bg-surface-subtle)',
                              color: 'var(--text-secondary)',
                              border: '1px solid var(--border-default)',
                            }}
                          >
                            Sinh viên
                          </span>
                        )}
                      </td>

                      {/* Trạng thái + Lối tắt hội thoại */}
                      <td className="py-3 px-3">
                        <div className="flex flex-col items-start gap-1">
                          {row.is_active ? (
                            <span
                              className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium"
                              style={{
                                backgroundColor: 'var(--status-success-bg)',
                                color: 'var(--status-success-text)',
                                border: '1px solid var(--status-success-border)',
                              }}
                            >
                              <span
                                className="w-1.5 h-1.5 rounded-full"
                                style={{ backgroundColor: 'var(--status-success-dot)' }}
                              />
                              <span>Hoạt động</span>
                            </span>
                          ) : (
                            <span
                              className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium"
                              style={{
                                backgroundColor: 'var(--status-danger-bg)',
                                color: 'var(--status-danger-text)',
                                border: '1px solid var(--status-danger-border)',
                              }}
                            >
                              <span
                                className="w-1.5 h-1.5 rounded-full"
                                style={{ backgroundColor: 'var(--status-danger-solid)' }}
                              />
                              <span>Đã khóa</span>
                            </span>
                          )}

                          {typeof row.conversation_count === 'number' &&
                            row.conversation_count > 0 && (
                              <Link
                                to={`/admin/conversations?user_id=${encodeURIComponent(row.id)}`}
                                className="inline-flex items-center gap-1 text-[11px] font-medium hover:underline tlu-tabular-nums"
                                style={{ color: 'var(--text-link)' }}
                              >
                                <MessageSquare className="w-3 h-3" />
                                <span>{row.conversation_count} phiên chat</span>
                              </Link>
                            )}
                        </div>
                      </td>

                      {/* Ngày tạo */}
                      <td
                        className="py-3 px-3 text-xs tlu-tabular-nums"
                        style={{ color: 'var(--text-secondary)' }}
                        title={formatDateTimeFull(row.created_at)}
                      >
                        {formatDateShort(row.created_at)}
                      </td>

                      {/* Thao tác */}
                      <td className="py-3 px-4 text-right">
                        <div className="inline-flex items-center justify-end gap-1.5">
                          <span title={isSelf ? SELF_PROTECT_TOOLTIP : undefined}>
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() =>
                                setPendingAction({
                                  type: 'toggle_role',
                                  target: row,
                                  nextRole: row.role === 'admin' ? 'student' : 'admin',
                                })
                              }
                              aria-label={`Đổi vai trò của ${row.full_name}`}
                              title={
                                isSelf
                                  ? SELF_PROTECT_TOOLTIP
                                  : row.role === 'admin'
                                    ? 'Hạ quyền xuống Sinh viên'
                                    : 'Cấp quyền Quản trị viên'
                              }
                              className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg text-xs font-medium transition-colors disabled:opacity-35 disabled:cursor-not-allowed"
                              style={{
                                backgroundColor: 'var(--bg-surface-subtle)',
                                color: 'var(--text-primary)',
                                border: '1px solid var(--border-default)',
                              }}
                            >
                              <Shield className="w-3.5 h-3.5" />
                              <span>Đổi quyền</span>
                            </button>
                          </span>

                          <span title={isSelf ? SELF_PROTECT_TOOLTIP : undefined}>
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() =>
                                setPendingAction({
                                  type: 'toggle_active',
                                  target: row,
                                  nextActive: !row.is_active,
                                })
                              }
                              aria-label={
                                row.is_active
                                  ? `Khóa tài khoản ${row.full_name}`
                                  : `Mở khóa tài khoản ${row.full_name}`
                              }
                              title={
                                isSelf
                                  ? SELF_PROTECT_TOOLTIP
                                  : row.is_active
                                    ? 'Khóa tài khoản'
                                    : 'Mở khóa tài khoản'
                              }
                              className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg text-xs font-medium transition-colors disabled:opacity-35 disabled:cursor-not-allowed"
                              style={{
                                backgroundColor: 'var(--bg-surface-subtle)',
                                color: 'var(--text-primary)',
                                border: '1px solid var(--border-default)',
                              }}
                            >
                              {row.is_active ? (
                                <>
                                  <Lock className="w-3.5 h-3.5" />
                                  <span>Khóa</span>
                                </>
                              ) : (
                                <>
                                  <Unlock className="w-3.5 h-3.5" />
                                  <span>Mở</span>
                                </>
                              )}
                            </button>
                          </span>

                          <span title={isSelf ? SELF_PROTECT_TOOLTIP : undefined}>
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() =>
                                setPendingAction({
                                  type: 'delete',
                                  target: row,
                                })
                              }
                              aria-label={`Xóa người dùng ${row.full_name}`}
                              title={isSelf ? SELF_PROTECT_TOOLTIP : 'Xóa vĩnh viễn người dùng'}
                              className="w-8 h-8 rounded-lg inline-flex items-center justify-center transition-colors hover:bg-[var(--status-danger-bg)] disabled:opacity-35 disabled:cursor-not-allowed"
                              style={{ color: 'var(--status-danger-text)' }}
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </span>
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

      {/* Mobile User Cards (< 768px) */}
      <div className="md:hidden space-y-3">
        {isLoading ? (
          [1, 2, 3].map((idx) => (
            <div key={idx} className="h-36 rounded-[14px] tlu-skeleton" />
          ))
        ) : users.length === 0 ? (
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
          users.map((row) => {
            const isSelf = currentUser?.id === row.id;
            return (
              <div
                key={row.id}
                className="rounded-[14px] p-4 space-y-3 shadow-xs"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-default)',
                }}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <p className="text-sm font-bold truncate">{row.full_name}</p>
                      {isSelf && (
                        <span
                          className="px-1.5 py-0.5 rounded text-[10px] font-bold"
                          style={{
                            backgroundColor: 'var(--status-info-bg)',
                            color: 'var(--status-info-text)',
                          }}
                        >
                          Bạn
                        </span>
                      )}
                    </div>
                    <p className="text-xs truncate mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                      {row.email}
                    </p>
                  </div>

                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <span
                      className="px-2 py-0.5 rounded-full text-[11px] font-semibold"
                      style={
                        row.role === 'admin'
                          ? {
                              backgroundColor: 'var(--brand-primary-soft)',
                              color: 'var(--brand-primary)',
                            }
                          : {
                              backgroundColor: 'var(--bg-surface-subtle)',
                              color: 'var(--text-secondary)',
                            }
                      }
                    >
                      {row.role === 'admin' ? 'Quản trị viên' : 'Sinh viên'}
                    </span>
                    <span
                      className="px-2 py-0.5 rounded-full text-[11px] font-medium"
                      style={
                        row.is_active
                          ? {
                              backgroundColor: 'var(--status-success-bg)',
                              color: 'var(--status-success-text)',
                            }
                          : {
                              backgroundColor: 'var(--status-danger-bg)',
                              color: 'var(--status-danger-text)',
                            }
                      }
                    >
                      {row.is_active ? '● Hoạt động' : '● Đã khóa'}
                    </span>
                  </div>
                </div>

                <div
                  className="flex items-center justify-between text-xs pt-2"
                  style={{
                    borderTop: '1px solid var(--border-subtle)',
                    color: 'var(--text-secondary)',
                  }}
                >
                  <span>
                    Mã SV:{' '}
                    <strong className="font-mono" style={{ color: 'var(--text-primary)' }}>
                      {row.student_code || '—'}
                    </strong>
                  </span>
                  <span className="tlu-tabular-nums">Tạo: {formatDateShort(row.created_at)}</span>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    disabled={isSelf}
                    title={isSelf ? SELF_PROTECT_TOOLTIP : undefined}
                    onClick={() =>
                      setPendingAction({
                        type: 'toggle_role',
                        target: row,
                        nextRole: row.role === 'admin' ? 'student' : 'admin',
                      })
                    }
                    className="flex-1 h-9 rounded-lg text-xs font-medium disabled:opacity-35"
                    style={{
                      backgroundColor: 'var(--bg-surface-subtle)',
                      border: '1px solid var(--border-default)',
                    }}
                  >
                    Đổi quyền
                  </button>
                  <button
                    type="button"
                    disabled={isSelf}
                    title={isSelf ? SELF_PROTECT_TOOLTIP : undefined}
                    onClick={() =>
                      setPendingAction({
                        type: 'toggle_active',
                        target: row,
                        nextActive: !row.is_active,
                      })
                    }
                    className="flex-1 h-9 rounded-lg text-xs font-medium disabled:opacity-35"
                    style={{
                      backgroundColor: 'var(--bg-surface-subtle)',
                      border: '1px solid var(--border-default)',
                    }}
                  >
                    {row.is_active ? 'Khóa' : 'Mở khóa'}
                  </button>
                  <button
                    type="button"
                    disabled={isSelf}
                    title={isSelf ? SELF_PROTECT_TOOLTIP : undefined}
                    onClick={() => setPendingAction({ type: 'delete', target: row })}
                    aria-label={`Xóa ${row.full_name}`}
                    className="w-9 h-9 rounded-lg flex items-center justify-center disabled:opacity-35"
                    style={{
                      backgroundColor: 'var(--status-danger-bg)',
                      color: 'var(--status-danger-text)',
                    }}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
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

      {/* Confirm Action Modal */}
      {pendingAction && (
        <ConfirmDialog
          open={Boolean(pendingAction)}
          title={
            pendingAction.type === 'delete'
              ? 'Xóa vĩnh viễn người dùng?'
              : pendingAction.type === 'toggle_active'
                ? pendingAction.nextActive
                  ? 'Mở khóa tài khoản người dùng?'
                  : 'Khóa tài khoản người dùng?'
                : pendingAction.nextRole === 'admin'
                  ? 'Cấp quyền Quản trị viên?'
                  : 'Hạ quyền xuống Sinh viên?'
          }
          description={
            pendingAction.type === 'delete' ? (
              <span>
                Tài khoản{' '}
                <strong style={{ color: 'var(--text-primary)' }}>
                  {pendingAction.target.full_name} ({pendingAction.target.email})
                </strong>{' '}
                cùng dữ liệu hội thoại liên quan sẽ bị xóa vĩnh viễn khỏi hệ thống. Nếu chỉ muốn tạm
                ngưng truy cập, hãy dùng chức năng <strong>Khóa tài khoản</strong>.
              </span>
            ) : pendingAction.type === 'toggle_active' ? (
              pendingAction.nextActive ? (
                <span>
                  Khôi phục quyền đăng nhập và tra cứu học vụ cho tài khoản{' '}
                  <strong style={{ color: 'var(--text-primary)' }}>
                    {pendingAction.target.full_name} ({pendingAction.target.email})
                  </strong>
                  .
                </span>
              ) : (
                <span>
                  Tài khoản{' '}
                  <strong style={{ color: 'var(--text-primary)' }}>
                    {pendingAction.target.full_name} ({pendingAction.target.email})
                  </strong>{' '}
                  sẽ không thể truy cập hệ thống cho tới khi được mở khóa lại.
                </span>
              )
            ) : pendingAction.nextRole === 'admin' ? (
              <span>
                Người dùng{' '}
                <strong style={{ color: 'var(--text-primary)' }}>
                  {pendingAction.target.full_name}
                </strong>{' '}
                sẽ có toàn quyền xem thống kê, quản lý tài khoản và xem lịch sử hội thoại trên hệ
                thống.
              </span>
            ) : (
              <span>
                Chuyển tài khoản{' '}
                <strong style={{ color: 'var(--text-primary)' }}>
                  {pendingAction.target.full_name}
                </strong>{' '}
                về vai trò Sinh viên thông thường (không còn quyền truy cập cổng Admin).
              </span>
            )
          }
          cancelLabel={pendingAction.type === 'delete' ? 'Giữ lại' : 'Hủy bỏ'}
          confirmLabel={
            pendingAction.type === 'delete'
              ? 'Xóa vĩnh viễn'
              : pendingAction.type === 'toggle_active'
                ? pendingAction.nextActive
                  ? 'Mở khóa'
                  : 'Khóa tài khoản'
                : pendingAction.nextRole === 'admin'
                  ? 'Xác nhận cấp quyền'
                  : 'Xác nhận đổi quyền'
          }
          variant={
            pendingAction.type === 'delete' ||
            (pendingAction.type === 'toggle_active' && !pendingAction.nextActive)
              ? 'danger'
              : 'brand'
          }
          isSubmitting={isSubmittingAction}
          onCancel={() => setPendingAction(null)}
          onConfirm={() => void handleConfirmPendingAction()}
        />
      )}
    </AdminShell>
  );
};
