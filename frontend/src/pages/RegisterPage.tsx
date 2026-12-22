import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, Eye, EyeOff, UserPlus } from 'lucide-react';
import { ApiError } from '../api/client';
import { AuthLayout } from '../components/auth/AuthLayout';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { normalizeStudentCode } from '../utils/format';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface RegisterErrors {
  full_name?: string;
  student_code?: string;
  email?: string;
  password?: string;
  confirm_password?: string;
}

function evaluatePasswordStrength(pwd: string): { level: 0 | 1 | 2 | 3; label: string; color: string } {
  if (!pwd) return { level: 0, label: '', color: 'var(--border-default)' };
  if (pwd.length < 8) {
    return { level: 1, label: 'Yếu (cần tối thiểu 8 ký tự)', color: 'var(--status-danger-solid)' };
  }
  const hasUpperOrLower = /[a-z]/.test(pwd) && /[A-Z]/.test(pwd);
  const hasNumber = /\d/.test(pwd);
  const hasSpecial = /[^A-Za-z0-9]/.test(pwd);
  const score = [pwd.length >= 10, hasUpperOrLower, hasNumber, hasSpecial].filter(Boolean).length;
  if (score >= 3) {
    return { level: 3, label: 'Mạnh', color: 'var(--status-success-dot)' };
  }
  return { level: 2, label: 'Trung bình', color: 'var(--status-warning-dot)' };
}

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { register } = useAuth();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState<string>('');
  const [studentCode, setStudentCode] = useState<string>('');
  const [email, setEmail] = useState<string>('');
  const [password, setPassword] = useState<string>('');
  const [confirmPassword, setConfirmPassword] = useState<string>('');
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [errors, setErrors] = useState<RegisterErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  const pwdStrength = useMemo(() => evaluatePasswordStrength(password), [password]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const nextErrors: RegisterErrors = {};
    const cleanedName = fullName.trim().replace(/\s+/g, ' ');
    const cleanedEmail = email.trim().toLowerCase();
    const cleanedCode = normalizeStudentCode(studentCode);

    if (cleanedName.length < 2) {
      nextErrors.full_name = 'Họ và tên phải có tối thiểu 2 ký tự.';
    }
    if (!cleanedEmail) {
      nextErrors.email = 'Vui lòng nhập email đăng nhập.';
    } else if (!EMAIL_REGEX.test(cleanedEmail)) {
      nextErrors.email = 'Định dạng email không hợp lệ.';
    }
    if (!password || password.length < 8) {
      nextErrors.password = 'Mật khẩu phải có tối thiểu 8 ký tự.';
    }
    if (!confirmPassword) {
      nextErrors.confirm_password = 'Vui lòng nhập lại mật khẩu xác nhận.';
    } else if (confirmPassword !== password) {
      nextErrors.confirm_password = 'Mật khẩu xác nhận không khớp.';
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setIsSubmitting(true);
    try {
      const result = await register({
        full_name: cleanedName,
        email: cleanedEmail,
        password,
        student_code: cleanedCode || null,
      });

      if (result.autoLoggedIn) {
        showToast('Đăng ký tài khoản thành công! Chào mừng bạn đến với TLU Học vụ AI.', 'success');
        navigate('/', { replace: true });
      } else {
        showToast('Đăng ký thành công! Vui lòng đăng nhập để bắt đầu.', 'success');
        navigate(`/login?email=${encodeURIComponent(cleanedEmail)}`, { replace: true });
      }
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 409 || (err.status === 400 && err.message.toLowerCase().includes('email'))) {
          setErrors((prev) => ({
            ...prev,
            email: 'Email này đã được đăng ký',
          }));
        } else {
          setFormError(err.message);
        }
      } else {
        setFormError('Không thể hoàn tất đăng ký lúc này. Vui lòng thử lại.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Đăng ký tài khoản sinh viên"
      subtitle="Lưu lịch sử tư vấn học vụ và cá nhân hóa tra cứu theo khóa học"
      footer={
        <span>
          Đã có tài khoản?{' '}
          <Link
            to="/login"
            className="font-semibold hover:underline"
            style={{ color: 'var(--brand-primary)' }}
          >
            Đăng nhập ngay
          </Link>
        </span>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-3.5">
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
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{formError}</span>
          </div>
        )}

        <div>
          <label
            htmlFor="reg-fullname"
            className="block text-sm font-medium mb-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Họ và tên <span style={{ color: 'var(--brand-primary)' }}>*</span>
          </label>
          <input
            id="reg-fullname"
            name="full_name"
            type="text"
            autoComplete="name"
            value={fullName}
            onChange={(e) => {
              setFullName(e.target.value);
              if (errors.full_name) setErrors((prev) => ({ ...prev, full_name: undefined }));
            }}
            placeholder="Nguyễn Minh Anh"
            className="w-full h-11 px-3.5 rounded-[10px] text-[16px]"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: `1px solid ${
                errors.full_name ? 'var(--status-danger-solid)' : 'var(--border-strong)'
              }`,
              color: 'var(--text-primary)',
            }}
          />
          {errors.full_name && (
            <p className="mt-1 text-xs font-medium" style={{ color: 'var(--status-danger-text)' }}>
              {errors.full_name}
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="reg-student-code"
            className="block text-sm font-medium mb-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Mã sinh viên{' '}
            <span className="font-normal text-xs" style={{ color: 'var(--text-tertiary)' }}>
              (khuyến nghị)
            </span>
          </label>
          <input
            id="reg-student-code"
            name="student_code"
            type="text"
            value={studentCode}
            onChange={(e) => setStudentCode(e.target.value.toUpperCase())}
            onBlur={() => setStudentCode((prev) => normalizeStudentCode(prev))}
            placeholder="VD: A45128 (có thể để trống nếu là học viên mới)"
            className="w-full h-11 px-3.5 rounded-[10px] text-[16px] font-mono placeholder:font-sans"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-strong)',
              color: 'var(--text-primary)',
            }}
          />
          <p className="mt-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>
            Giúp hệ thống gợi ý nhanh khóa học của bạn
          </p>
        </div>

        <div>
          <label
            htmlFor="reg-email"
            className="block text-sm font-medium mb-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Email đăng nhập <span style={{ color: 'var(--brand-primary)' }}>*</span>
          </label>
          <input
            id="reg-email"
            name="email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (errors.email) setErrors((prev) => ({ ...prev, email: undefined }));
            }}
            placeholder="a45128@thanglong.edu.vn"
            className="w-full h-11 px-3.5 rounded-[10px] text-[16px]"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: `1px solid ${
                errors.email ? 'var(--status-danger-solid)' : 'var(--border-strong)'
              }`,
              color: 'var(--text-primary)',
            }}
          />
          {errors.email && (
            <p className="mt-1 text-xs font-medium" style={{ color: 'var(--status-danger-text)' }}>
              {errors.email}
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="reg-password"
            className="block text-sm font-medium mb-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Mật khẩu <span style={{ color: 'var(--brand-primary)' }}>*</span>
          </label>
          <div className="relative">
            <input
              id="reg-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (errors.password) setErrors((prev) => ({ ...prev, password: undefined }));
              }}
              placeholder="Tối thiểu 8 ký tự"
              className="w-full h-11 pl-3.5 pr-11 rounded-[10px] text-[16px]"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: `1px solid ${
                  errors.password ? 'var(--status-danger-solid)' : 'var(--border-strong)'
                }`,
                color: 'var(--text-primary)',
              }}
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              className="absolute right-1.5 top-1/2 -translate-y-1/2 w-9 h-9 rounded-lg flex items-center justify-center"
              style={{ color: 'var(--text-tertiary)' }}
            >
              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>

          {password.length > 0 && (
            <div className="mt-2">
              <div className="grid grid-cols-3 gap-1.5">
                {[1, 2, 3].map((bar) => (
                  <div
                    key={bar}
                    className="h-1 rounded-full transition-colors"
                    style={{
                      backgroundColor:
                        pwdStrength.level >= bar ? pwdStrength.color : 'var(--border-default)',
                    }}
                  />
                ))}
              </div>
              <p className="mt-1 text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                Độ mạnh mật khẩu: <span className="font-medium">{pwdStrength.label}</span>
              </p>
            </div>
          )}

          {errors.password && (
            <p className="mt-1 text-xs font-medium" style={{ color: 'var(--status-danger-text)' }}>
              {errors.password}
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="reg-confirm-password"
            className="block text-sm font-medium mb-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Xác nhận mật khẩu <span style={{ color: 'var(--brand-primary)' }}>*</span>
          </label>
          <input
            id="reg-confirm-password"
            name="confirm_password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => {
              setConfirmPassword(e.target.value);
              if (errors.confirm_password)
                setErrors((prev) => ({ ...prev, confirm_password: undefined }));
            }}
            placeholder="Nhập lại mật khẩu"
            className="w-full h-11 px-3.5 rounded-[10px] text-[16px]"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: `1px solid ${
                errors.confirm_password ? 'var(--status-danger-solid)' : 'var(--border-strong)'
              }`,
              color: 'var(--text-primary)',
            }}
          />
          {errors.confirm_password && (
            <p className="mt-1 text-xs font-medium" style={{ color: 'var(--status-danger-text)' }}>
              {errors.confirm_password}
            </p>
          )}
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full h-11 mt-2 rounded-[10px] text-sm font-semibold text-white flex items-center justify-center gap-2 transition-colors disabled:opacity-60"
          style={{ backgroundColor: 'var(--brand-primary)' }}
        >
          <UserPlus className="w-4 h-4" />
          <span>{isSubmitting ? 'Đang tạo tài khoản...' : 'Đăng ký tài khoản'}</span>
        </button>
      </form>
    </AuthLayout>
  );
};
