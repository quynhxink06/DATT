import React from 'react';
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';

const FullScreenLoader: React.FC = () => (
  <div
    className="min-h-[100dvh] flex flex-col items-center justify-center gap-3 px-4"
    style={{ backgroundColor: 'var(--bg-app)', color: 'var(--text-secondary)' }}
  >
    <div
      className="w-9 h-9 rounded-full border-2 border-t-transparent animate-spin"
      style={{ borderColor: 'var(--brand-primary)', borderTopColor: 'transparent' }}
    />
    <p className="text-sm font-medium">Đang xác thực phiên làm việc...</p>
  </div>
);

export const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) return <FullScreenLoader />;

  if (!isAuthenticated) {
    const redirectTarget = `${location.pathname}${location.search}`;
    const search =
      redirectTarget && redirectTarget !== '/'
        ? `?redirect=${encodeURIComponent(redirectTarget)}`
        : '';
    return <Navigate to={`/login${search}`} replace />;
  }

  return <>{children}</>;
};

export const PublicOnlyRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, isLoading } = useAuth();
  const [searchParams] = useSearchParams();

  if (isLoading) return <FullScreenLoader />;

  if (isAuthenticated) {
    const redirect = searchParams.get('redirect');
    const safeTarget = redirect && redirect.startsWith('/') ? redirect : '/';
    return <Navigate to={safeTarget} replace />;
  }

  return <>{children}</>;
};

export const AdminRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) return <FullScreenLoader />;

  if (!isAuthenticated || !user) {
    const redirectTarget = `${location.pathname}${location.search}`;
    return <Navigate to={`/login?redirect=${encodeURIComponent(redirectTarget)}`} replace />;
  }

  if (user.role !== 'admin') {
    return (
      <div
        className="min-h-[100dvh] flex items-center justify-center p-6"
        style={{ backgroundColor: 'var(--bg-app)' }}
      >
        <div
          className="max-w-md w-full rounded-[14px] p-8 text-center shadow-md"
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-default)',
          }}
        >
          <div
            className="w-14 h-14 mx-auto rounded-full flex items-center justify-center mb-4"
            style={{
              backgroundColor: 'var(--brand-primary-soft)',
              color: 'var(--brand-primary)',
              border: '1px solid var(--brand-primary-border)',
            }}
          >
            <Lock className="w-6 h-6" />
          </div>
          <span
            className="inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold mb-2"
            style={{
              backgroundColor: 'var(--status-danger-bg)',
              color: 'var(--status-danger-text)',
              border: '1px solid var(--status-danger-border)',
            }}
          >
            403 — Không có quyền truy cập
          </span>
          <h1
            className="text-xl font-bold mt-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Khu vực dành riêng cho Quản trị viên hệ thống
          </h1>
          <p
            className="mt-2 text-sm leading-relaxed"
            style={{ color: 'var(--text-secondary)' }}
          >
            Tài khoản sinh viên / học viên không có quyền truy cập cổng quản trị RAG. Bạn có thể
            quay lại không gian Tư vấn Học vụ AI để tiếp tục tra cứu quy chế.
          </p>
          <div className="mt-6">
            <Link
              to="/"
              className="inline-flex items-center justify-center px-5 h-11 rounded-[10px] text-sm font-semibold text-white transition-colors"
              style={{ backgroundColor: 'var(--brand-primary)' }}
            >
              Quay về Tư vấn Học vụ
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};
