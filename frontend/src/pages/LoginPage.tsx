import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, Eye, EyeOff, Lock, LogIn } from 'lucide-react';
import { ApiError } from '../api/client';
import { AuthLayout } from '../components/auth/AuthLayout';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const LoginPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { login } = useAuth();
  const { showToast } = useToast();

  const [email, setEmail] = useState<string>(searchParams.get('email') || '');
  const [password, setPassword] = useState<string>('');
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isAccountLocked, setIsAccountLocked] = useState<boolean>(false);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setIsAccountLocked(false);

    const nextErrors: { email?: string; password?: string } = {};
    const trimmedEmail = email.trim();

    if (!trimmedEmail) {
      nextErrors.email = 'Vui lòng nhập email tài khoản.';
    } else if (!EMAIL_REGEX.test(trimmedEmail)) {
      nextErrors.email = 'Định dạng email không hợp lệ.';
    }

    if (!password) {
      nextErrors.password = 'Vui lòng nhập mật khẩu.';
    }

    setFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setIsSubmitting(true);
    try {
      const profile = await login({ email: trimmedEmail, password });
      showToast(`Chào mừng ${profile.full_name} quay trở lại!`, 'success');
      const redirect = searchParams.get('redirect');
      const target = redirect && redirect.startsWith('/') ? redirect : '/';
      navigate(target, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 403) {
          setIsAccountLocked(true);
          setFormError(
            'Tài khoản của bạn hiện đang tạm khóa. Vui lòng liên hệ Quản trị viên học vụ để được hỗ trợ.'
          );
        } else {
          setFormError(err.message);
        }
      } else {
        setFormError('Đăng nhập thất bại. Vui lòng thử lại sau.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Đăng nhập hệ thống"
      subtitle="Dành cho Sinh viên, Học viên & Cán bộ Đại học Thăng Long"
      footer={
        <span>
          Chưa có tài khoản sinh viên?{' '}
          <Link
            to="/register"
            className="font-semibold hover:underline"
            style={{ color: 'var(--brand-primary)' }}
          >
            Đăng ký tài khoản
          </Link>
        </span>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {formError && (
          <div
            role="alert"
            className="p-3.5 rounded-[10px] flex items-start gap-2.5 text-sm"
            style={{
              backgroundColor: 'var(--status-danger-bg)',
              border: '1px solid var(--status-danger-border)',
              color: 'var(--status-danger-text)',
            }}
          >
            {isAccountLocked ? (
              <Lock className="w-4 h-4 mt-0.5 shrink-0" />
            ) : (
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            )}
            <span className="leading-snug">{formError}</span>
          </div>
        )}

        <div>
          <label
            htmlFor="login-email"
            className="block text-sm font-medium mb-1.5"
            style={{ color: 'var(--text-primary)' }}
          >
            Email tài khoản
          </label>
          <input
            id="login-email"
            name="email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (fieldErrors.email) setFieldErrors((prev) => ({ ...prev, email: undefined }));
            }}
            placeholder="a45128@thanglong.edu.vn"
            className="w-full h-11 px-3.5 rounded-[10px] text-[16px] transition-colors"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: `1px solid ${
                fieldErrors.email ? 'var(--status-danger-solid)' : 'var(--border-strong)'
              }`,
              color: 'var(--text-primary)',
            }}
          />
          {fieldErrors.email && (
            <p className="mt-1 text-xs font-medium" style={{ color: 'var(--status-danger-text)' }}>
              {fieldErrors.email}
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="login-password"
            className="block text-sm font-medium mb-1.5"
            style={{ color: 'var(--text-primary)' }}
          >
            Mật khẩu
          </label>
          <div className="relative">
            <input
              id="login-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password)
                  setFieldErrors((prev) => ({ ...prev, password: undefined }));
              }}
              placeholder="Nhập mật khẩu của bạn"
              className="w-full h-11 pl-3.5 pr-11 rounded-[10px] text-[16px] transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: `1px solid ${
                  fieldErrors.password ? 'var(--status-danger-solid)' : 'var(--border-strong)'
                }`,
                color: 'var(--text-primary)',
              }}
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              className="absolute right-1.5 top-1/2 -translate-y-1/2 w-9 h-9 rounded-lg flex items-center justify-center transition-colors"
              style={{ color: 'var(--text-tertiary)' }}
            >
              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
          {fieldErrors.password && (
            <p className="mt-1 text-xs font-medium" style={{ color: 'var(--status-danger-text)' }}>
              {fieldErrors.password}
            </p>
          )}
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full h-11 mt-2 rounded-[10px] text-sm font-semibold text-white flex items-center justify-center gap-2 transition-colors disabled:opacity-60"
          style={{
            backgroundColor: 'var(--brand-primary)',
          }}
        >
          <LogIn className="w-4 h-4" />
          <span>{isSubmitting ? 'Đang đăng nhập...' : 'Đăng nhập'}</span>
        </button>
      </form>
    </AuthLayout>
  );
};
