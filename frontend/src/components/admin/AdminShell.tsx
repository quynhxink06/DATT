import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import {
  ArrowLeft,
  BarChart3,
  LogOut,
  Menu,
  MessageSquareText,
  Moon,
  Sun,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useTheme } from '../../contexts/ThemeContext';
import { getInitials } from '../../utils/format';

interface AdminShellProps {
  children: React.ReactNode;
}

export const AdminShell: React.FC<AdminShellProps> = ({ children }) => {
  const { user, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const [mobileMenuOpen, setMobileMenuOpen] = useState<boolean>(false);

  if (!user) return null;

  const navItems = [
    {
      to: '/admin',
      end: true,
      label: 'Tổng quan hệ thống',
      icon: BarChart3,
    },
    {
      to: '/admin/users',
      end: false,
      label: 'Quản lý người dùng',
      icon: Users,
    },
    {
      to: '/admin/conversations',
      end: false,
      label: 'Quản lý cuộc trò chuyện',
      icon: MessageSquareText,
    },
  ];

  const sidebarContent = (
    <div
      className="h-full flex flex-col justify-between select-none"
      style={{
        backgroundColor: 'var(--bg-surface)',
        borderRight: '1px solid var(--border-default)',
      }}
    >
      <div>
        {/* Brand Header */}
        <div
          className="h-14 px-4 flex items-center justify-between"
          style={{ borderBottom: '1px solid var(--border-subtle)' }}
        >
          <div className="flex items-center gap-2.5">
            <div
              className="w-8 h-8 rounded-[9px] flex items-center justify-center text-white font-bold text-xs"
              style={{ backgroundColor: 'var(--brand-primary)' }}
            >
              TLU
            </div>
            <div>
              <p className="text-xs font-extrabold tracking-wider uppercase" style={{ color: 'var(--text-primary)' }}>
                TLU RAG ADMIN
              </p>
              <p className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                Quản trị Học vụ
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Đóng menu quản trị"
            className="lg:hidden w-9 h-9 rounded-lg flex items-center justify-center"
            style={{ color: 'var(--text-secondary)' }}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="p-3 space-y-1" aria-label="Điều hướng quản trị">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenuOpen(false)}
                className="flex items-center gap-3 px-3 py-2.5 rounded-r-[9px] text-sm transition-colors"
                style={({ isActive }) =>
                  isActive
                    ? {
                        backgroundColor: 'var(--bg-surface-active)',
                        borderLeft: '3px solid var(--brand-primary)',
                        color: 'var(--text-brand)',
                        fontWeight: 600,
                      }
                    : {
                        borderLeft: '3px solid transparent',
                        color: 'var(--text-secondary)',
                        fontWeight: 500,
                      }
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      {/* Bottom: Back to Chat + Admin Account */}
      <div
        className="p-3 space-y-2.5"
        style={{ borderTop: '1px solid var(--border-default)' }}
      >
        <Link
          to="/"
          onClick={() => setMobileMenuOpen(false)}
          className="w-full h-9 px-3 rounded-[9px] text-xs font-semibold flex items-center justify-center gap-2 transition-colors"
          style={{
            backgroundColor: 'var(--bg-surface-subtle)',
            color: 'var(--text-primary)',
            border: '1px solid var(--border-strong)',
          }}
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Quay lại Chat Tư vấn</span>
        </Link>

        <div
          className="p-2.5 rounded-[10px] flex items-center justify-between gap-2"
          style={{
            backgroundColor: 'var(--bg-surface-subtle)',
            border: '1px solid var(--border-default)',
          }}
        >
          <div className="flex items-center gap-2 min-w-0">
            <div
              className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0"
              style={{
                backgroundColor: 'var(--brand-primary-soft)',
                color: 'var(--brand-primary)',
              }}
            >
              {getInitials(user.full_name)}
            </div>
            <div className="min-w-0">
              <p className="text-xs font-semibold truncate" style={{ color: 'var(--text-primary)' }}>
                {user.full_name}
              </p>
              <p className="text-[11px] truncate" style={{ color: 'var(--text-tertiary)' }}>
                {user.email}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-0.5 shrink-0">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
              className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[var(--bg-surface-hover)]"
              style={{ color: 'var(--text-secondary)' }}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              type="button"
              onClick={() => logout('Đã đăng xuất khỏi cổng Quản trị.')}
              aria-label="Đăng xuất"
              className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[var(--status-danger-bg)]"
              style={{ color: 'var(--status-danger-text)' }}
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div
      className="min-h-[100dvh] flex flex-col lg:flex-row"
      style={{ backgroundColor: 'var(--bg-app)' }}
    >
      {/* Mobile Topbar */}
      <header
        className="lg:hidden h-14 px-4 flex items-center justify-between sticky top-0"
        style={{
          zIndex: 'var(--z-sticky)',
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-default)',
        }}
      >
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Mở menu quản trị"
            className="w-10 h-10 -ml-2 rounded-lg flex items-center justify-center"
            style={{ color: 'var(--text-primary)' }}
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>
            TLU RAG ADMIN
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/"
            className="px-2.5 py-1.5 rounded-lg text-xs font-semibold"
            style={{
              backgroundColor: 'var(--bg-surface-subtle)',
              color: 'var(--text-primary)',
              border: '1px solid var(--border-default)',
            }}
          >
            Chat RAG
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
            className="w-9 h-9 rounded-lg flex items-center justify-center"
            style={{
              backgroundColor: 'var(--bg-surface-subtle)',
              color: 'var(--text-secondary)',
            }}
          >
            {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </header>

      {/* Desktop Fixed Sidebar */}
      <aside
        className="hidden lg:block shrink-0 sticky top-0 h-[100dvh]"
        style={{ width: 'var(--sidebar-admin-width)' }}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Menu cổng quản trị"
          className="fixed inset-0 lg:hidden flex"
          style={{
            zIndex: 'var(--z-drawer)',
            backgroundColor: 'var(--bg-overlay)',
          }}
          onClick={() => setMobileMenuOpen(false)}
        >
          <div className="w-[260px] h-full shadow-lg" onClick={(e) => e.stopPropagation()}>
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Content Container */}
      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:py-6 lg:px-8">
        <div className="max-w-[1280px] mx-auto">{children}</div>
      </main>
    </div>
  );
};
