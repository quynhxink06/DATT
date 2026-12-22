import React from 'react';
import { CheckCircle2, GraduationCap, Moon, Sun } from 'lucide-react';
import { useTheme } from '../../contexts/ThemeContext';

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export const AuthLayout: React.FC<AuthLayoutProps> = ({
  title,
  subtitle,
  children,
  footer,
}) => {
  const { isDark, toggleTheme } = useTheme();

  return (
    <div
      className="min-h-[100dvh] flex flex-col lg:flex-row"
      style={{ backgroundColor: 'var(--bg-app)' }}
    >
      {/* Mobile Header (< 1024px) */}
      <header
        className="lg:hidden h-16 px-4 flex items-center justify-between shrink-0"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-default)',
        }}
      >
        <div className="flex items-center gap-2.5">
          <div
            className="w-9 h-9 rounded-[10px] flex items-center justify-center text-white font-bold text-sm"
            style={{ backgroundColor: 'var(--brand-primary)' }}
          >
            TLU
          </div>
          <div>
            <p className="text-sm font-bold leading-tight" style={{ color: 'var(--text-primary)' }}>
              TLU Học vụ AI
            </p>
            <p className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
              Đại học Thăng Long
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
          className="w-10 h-10 rounded-[10px] flex items-center justify-center transition-colors"
          style={{
            backgroundColor: 'var(--bg-surface-subtle)',
            color: 'var(--text-primary)',
            border: '1px solid var(--border-default)',
          }}
        >
          {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>
      </header>

      {/* Desktop Hero Left Column (44% width) */}
      <aside
        className="hidden lg:flex lg:w-[44%] flex-col justify-between p-10 text-white relative overflow-hidden"
        style={{
          background: 'linear-gradient(145deg, #4C0519 0%, #881337 100%)',
        }}
      >
        <div
          className="absolute -right-24 -top-24 w-80 h-80 rounded-full pointer-events-none opacity-15"
          style={{ background: 'radial-gradient(circle, #FDA4AF 0%, transparent 70%)' }}
        />
        <div
          className="absolute -left-20 -bottom-20 w-72 h-72 rounded-full pointer-events-none opacity-10"
          style={{ background: 'radial-gradient(circle, #FFFFFF 0%, transparent 70%)' }}
        />

        <div className="relative z-10">
          <div className="inline-flex items-center gap-3 px-3.5 py-2 rounded-full bg-white/10 backdrop-blur-sm border border-white/15">
            <GraduationCap className="w-5 h-5 text-rose-200" />
            <span className="text-xs font-semibold tracking-wider uppercase text-rose-50">
              Đại học Thăng Long — Trợ lý Học vụ AI
            </span>
          </div>

          <h1 className="mt-8 text-[30px] font-bold leading-tight tracking-tight text-white">
            Tra cứu quy chế, học phí, học bổng và tốt nghiệp chính xác từ văn bản gốc.
          </h1>
          <p className="mt-4 text-sm text-rose-100/90 leading-relaxed max-w-md">
            Hệ thống tư vấn học vụ thông minh ứng dụng truy xuất ngữ nghĩa Hybrid RAG giúp sinh
            viên và cán bộ đối chiếu điều khoản nhanh chóng, minh bạch.
          </p>

          <ul className="mt-8 space-y-4">
            <li className="flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-rose-200 shrink-0 mt-0.5" />
              <span className="text-sm text-rose-50 leading-relaxed">
                <strong className="font-semibold text-white">1.486+</strong> thông báo &amp; quy
                chế chính thức từ <code className="text-rose-100 font-mono">thanglong.edu.vn</code>.
              </span>
            </li>
            <li className="flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-rose-200 shrink-0 mt-0.5" />
              <span className="text-sm text-rose-50 leading-relaxed">
                Trích dẫn trực tiếp tới từng <strong className="font-semibold text-white">Chương, Điều, Khoản</strong> và tệp đính kèm gốc.
              </span>
            </li>
            <li className="flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-rose-200 shrink-0 mt-0.5" />
              <span className="text-sm text-rose-50 leading-relaxed">
                Lọc thông minh theo <strong className="font-semibold text-white">Khóa (K35–K39)</strong> và <strong className="font-semibold text-white">Năm học áp dụng</strong> để tránh nhầm văn bản hết hiệu lực.
              </span>
            </li>
          </ul>
        </div>

        <div className="relative z-10 flex items-center justify-between pt-6 border-t border-white/15">
          <p className="text-xs text-rose-100/80">
            Hệ thống hỗ trợ sinh viên &amp; phòng ban học vụ ĐH Thăng Long
          </p>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-white/10 hover:bg-white/20 border border-white/15 text-white transition-colors"
          >
            {isDark ? (
              <>
                <Sun className="w-3.5 h-3.5" />
                <span>Chế độ Sáng</span>
              </>
            ) : (
              <>
                <Moon className="w-3.5 h-3.5" />
                <span>Chế độ Tối</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Form Right Column (56% width on desktop) */}
      <main className="flex-1 flex items-center justify-center p-4 sm:p-6 lg:p-10">
        <div
          className="w-full max-w-[440px] rounded-[14px] p-5 sm:p-8 shadow-md"
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-default)',
          }}
        >
          <div>
            <h2
              className="text-xl sm:text-2xl font-bold tracking-tight"
              style={{ color: 'var(--text-primary)' }}
            >
              {title}
            </h2>
            <p className="mt-1.5 text-sm" style={{ color: 'var(--text-secondary)' }}>
              {subtitle}
            </p>
          </div>

          <div className="mt-6">{children}</div>

          {footer && (
            <div
              className="mt-6 pt-5 text-center text-sm"
              style={{
                borderTop: '1px solid var(--border-subtle)',
                color: 'var(--text-secondary)',
              }}
            >
              {footer}
            </div>
          )}
        </div>
      </main>
    </div>
  );
};
