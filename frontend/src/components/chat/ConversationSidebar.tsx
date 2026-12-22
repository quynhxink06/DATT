import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Check,
  LogOut,
  MessageSquare,
  Moon,
  PanelLeftClose,
  Pencil,
  Plus,
  Search,
  Settings,
  Sun,
  Trash2,
  X,
} from 'lucide-react';
import { ConversationSummary, UserProfile } from '../../types/api';
import { useTheme } from '../../contexts/ThemeContext';
import { getInitials, groupConversationsByDate } from '../../utils/format';

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  isLoading: boolean;
  user: UserProfile;
  mobileOpen: boolean;
  desktopCollapsed: boolean;
  onCloseMobile: () => void;
  onToggleDesktopCollapse: () => void;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onRenameConversation: (id: string, newTitle: string) => Promise<void>;
  onRequestDeleteConversation: (conv: ConversationSummary) => void;
  onLogout: () => void;
}

export const ConversationSidebar: React.FC<ConversationSidebarProps> = ({
  conversations,
  activeConversationId,
  isLoading,
  user,
  mobileOpen,
  desktopCollapsed,
  onCloseMobile,
  onToggleDesktopCollapse,
  onSelectConversation,
  onNewChat,
  onRenameConversation,
  onRequestDeleteConversation,
  onLogout,
}) => {
  const { isDark, toggleTheme } = useTheme();
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState<string>('');
  const [isSavingTitle, setIsSavingTitle] = useState<boolean>(false);

  const filteredConversations = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) => c.title.toLowerCase().includes(q));
  }, [conversations, searchQuery]);

  const groups = useMemo(
    () => groupConversationsByDate(filteredConversations),
    [filteredConversations]
  );

  const startEditing = (conv: ConversationSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingId(conv.id);
    setEditTitle(conv.title);
  };

  const cancelEditing = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    setEditingId(null);
    setEditTitle('');
  };

  const commitEditing = async (convId: string) => {
    const cleaned = editTitle.trim();
    if (!cleaned) return;
    setIsSavingTitle(true);
    try {
      await onRenameConversation(convId, cleaned);
      setEditingId(null);
    } finally {
      setIsSavingTitle(false);
    }
  };

  const sidebarContent = (
    <div
      className="h-full flex flex-col select-none"
      style={{
        backgroundColor: 'var(--bg-surface-subtle)',
        borderRight: '1px solid var(--border-default)',
      }}
    >
      {/* Brand Top Row */}
      <div className="h-14 px-3.5 flex items-center justify-between shrink-0">
        <button
          type="button"
          onClick={() => {
            onNewChat();
            onCloseMobile();
          }}
          className="flex items-center gap-2.5 text-left min-w-0"
        >
          <div
            className="w-8 h-8 rounded-[9px] flex items-center justify-center text-white font-bold text-xs shrink-0"
            style={{ backgroundColor: 'var(--brand-primary)' }}
          >
            TLU
          </div>
          <div className="truncate">
            <p className="text-sm font-bold leading-tight truncate" style={{ color: 'var(--text-primary)' }}>
              Học vụ AI
            </p>
            <p className="text-[11px] truncate" style={{ color: 'var(--text-tertiary)' }}>
              ĐH Thăng Long
            </p>
          </div>
        </button>

        {/* Desktop collapse button */}
        <button
          type="button"
          onClick={onToggleDesktopCollapse}
          aria-label="Thu gọn thanh bên"
          className="hidden lg:flex w-8 h-8 rounded-lg items-center justify-center transition-colors hover:bg-[var(--bg-surface-hover)]"
          style={{ color: 'var(--text-secondary)' }}
        >
          <PanelLeftClose className="w-4 h-4" />
        </button>

        {/* Mobile close button */}
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Đóng lịch sử hội thoại"
          className="lg:hidden w-10 h-10 rounded-lg flex items-center justify-center"
          style={{ color: 'var(--text-secondary)' }}
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* New Chat CTA + Search */}
      <div className="px-3 pb-2.5 space-y-2 shrink-0">
        <button
          type="button"
          onClick={() => {
            onNewChat();
            onCloseMobile();
          }}
          className="w-full h-10 px-3.5 rounded-[10px] text-sm font-semibold text-white flex items-center justify-center gap-2 shadow-xs transition-colors"
          style={{ backgroundColor: 'var(--brand-primary)' }}
        >
          <Plus className="w-4 h-4" />
          <span>Cuộc trò chuyện mới</span>
        </button>

        <div className="relative">
          <Search
            className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            style={{ color: 'var(--text-tertiary)' }}
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Tìm lịch sử hội thoại..."
            aria-label="Tìm kiếm lịch sử hội thoại"
            className="w-full h-9 pl-8 pr-3 rounded-[9px] text-xs transition-colors"
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-default)',
              color: 'var(--text-primary)',
            }}
          />
        </div>
      </div>

      {/* Conversation List */}
      <div className="flex-1 overflow-y-auto px-2.5 py-1 space-y-4">
        {isLoading ? (
          <div className="space-y-2 px-1 pt-2">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="h-9 rounded-[9px] tlu-skeleton" />
            ))}
          </div>
        ) : groups.length === 0 ? (
          <div className="px-3 py-8 text-center">
            <MessageSquare
              className="w-7 h-7 mx-auto mb-2 opacity-50"
              style={{ color: 'var(--text-tertiary)' }}
            />
            <p className="text-xs font-semibold" style={{ color: 'var(--text-secondary)' }}>
              {searchQuery.trim() ? 'Không khớp cuộc trò chuyện nào' : 'Chưa có cuộc trò chuyện nào'}
            </p>
            <p className="mt-1 text-[11.5px] leading-relaxed" style={{ color: 'var(--text-tertiary)' }}>
              {searchQuery.trim()
                ? 'Thử nhập từ khóa khác để tìm kiếm.'
                : 'Các câu hỏi tư vấn học vụ của bạn sẽ tự động lưu tại đây để tra cứu lại.'}
            </p>
          </div>
        ) : (
          groups.map((group) => (
            <div key={group.label}>
              <p
                className="px-2.5 mb-1 text-[10.5px] font-semibold tracking-wider uppercase"
                style={{ color: 'var(--text-tertiary)' }}
              >
                {group.label}
              </p>
              <ul className="space-y-0.5">
                {group.items.map((conv) => {
                  const isActive = conv.id === activeConversationId;
                  const isEditing = conv.id === editingId;

                  return (
                    <li key={conv.id}>
                      {isEditing ? (
                        <div
                          className="flex items-center gap-1 px-2 py-1.5 rounded-[9px]"
                          style={{
                            backgroundColor: 'var(--bg-surface)',
                            border: '1px solid var(--brand-primary)',
                          }}
                        >
                          <input
                            type="text"
                            autoFocus
                            disabled={isSavingTitle}
                            value={editTitle}
                            onChange={(e) => setEditTitle(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') {
                                e.preventDefault();
                                void commitEditing(conv.id);
                              } else if (e.key === 'Escape') {
                                cancelEditing();
                              }
                            }}
                            className="flex-1 min-w-0 bg-transparent text-xs font-medium focus:outline-none focus:shadow-none"
                            style={{ color: 'var(--text-primary)' }}
                          />
                          <button
                            type="button"
                            disabled={isSavingTitle}
                            onClick={() => void commitEditing(conv.id)}
                            aria-label="Lưu tên hội thoại"
                            className="p-1 rounded hover:opacity-80"
                            style={{ color: 'var(--status-success-text)' }}
                          >
                            <Check className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            disabled={isSavingTitle}
                            onClick={cancelEditing}
                            aria-label="Hủy đổi tên"
                            className="p-1 rounded hover:opacity-80"
                            style={{ color: 'var(--text-tertiary)' }}
                          >
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ) : (
                        <div
                          role="button"
                          tabIndex={0}
                          onClick={() => {
                            onSelectConversation(conv.id);
                            onCloseMobile();
                          }}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              onSelectConversation(conv.id);
                              onCloseMobile();
                            }
                          }}
                          className="group flex items-center justify-between gap-1.5 px-2.5 py-2 rounded-[9px] text-left cursor-pointer transition-colors"
                          style={{
                            backgroundColor: isActive
                              ? 'var(--bg-surface-active)'
                              : 'transparent',
                            color: isActive ? 'var(--text-brand)' : 'var(--text-primary)',
                          }}
                        >
                          <span
                            className={`text-[13px] truncate flex-1 ${
                              isActive ? 'font-semibold' : 'font-normal'
                            }`}
                            title={conv.title}
                          >
                            {conv.title}
                          </span>
                          <div
                            className={`flex items-center gap-0.5 shrink-0 ${
                              isActive
                                ? 'opacity-100'
                                : 'opacity-100 lg:opacity-0 lg:group-hover:opacity-100'
                            } transition-opacity`}
                          >
                            <button
                              type="button"
                              onClick={(e) => startEditing(conv, e)}
                              aria-label={`Đổi tên hội thoại ${conv.title}`}
                              className="w-7 h-7 rounded-md flex items-center justify-center hover:bg-[var(--bg-surface-hover)]"
                              style={{ color: 'var(--text-secondary)' }}
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onRequestDeleteConversation(conv);
                              }}
                              aria-label={`Xóa hội thoại ${conv.title}`}
                              className="w-7 h-7 rounded-md flex items-center justify-center hover:bg-[var(--status-danger-bg)]"
                              style={{ color: 'var(--status-danger-text)' }}
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))
        )}
      </div>

      {/* Footer: Admin Portal Button (Admin only) + User Profile */}
      <div
        className="p-3 space-y-2.5 shrink-0"
        style={{ borderTop: '1px solid var(--border-default)' }}
      >
        {user.role === 'admin' && (
          <Link
            to="/admin"
            onClick={onCloseMobile}
            className="w-full h-9 px-3 rounded-[9px] text-xs font-semibold flex items-center justify-center gap-2 transition-colors"
            style={{
              backgroundColor: 'var(--brand-primary-soft)',
              color: 'var(--brand-primary)',
              border: '1px solid var(--brand-primary-border)',
            }}
          >
            <Settings className="w-3.5 h-3.5" />
            <span>Quản trị hệ thống (Admin)</span>
          </Link>
        )}

        <div
          className="p-2.5 rounded-[10px] flex items-center justify-between gap-2"
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-default)',
          }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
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
              <div className="flex items-center gap-1.5 mt-0.5">
                {user.role === 'admin' ? (
                  <span
                    className="px-1.5 py-0.2 rounded text-[10px] font-bold uppercase"
                    style={{
                      backgroundColor: 'var(--brand-primary-soft)',
                      color: 'var(--brand-primary)',
                    }}
                  >
                    ADMIN
                  </span>
                ) : (
                  <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                    Sinh viên
                  </span>
                )}
                {user.student_code && (
                  <span
                    className="text-[11px] font-mono"
                    style={{ color: 'var(--text-secondary)' }}
                  >
                    · {user.student_code}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
              title={isDark ? 'Giao diện Sáng' : 'Giao diện Tối'}
              className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors hover:bg-[var(--bg-surface-subtle)]"
              style={{ color: 'var(--text-secondary)' }}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              type="button"
              onClick={onLogout}
              aria-label="Đăng xuất tài khoản"
              title="Đăng xuất"
              className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors hover:bg-[var(--status-danger-bg)]"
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
    <>
      {/* Desktop Static Sidebar */}
      {!desktopCollapsed && (
        <aside
          className="hidden lg:block shrink-0 h-[100dvh]"
          style={{ width: 'var(--sidebar-chat-width)' }}
        >
          {sidebarContent}
        </aside>
      )}

      {/* Mobile Slide-over Drawer */}
      {mobileOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Lịch sử hội thoại"
          className="fixed inset-0 lg:hidden flex"
          style={{
            zIndex: 'var(--z-drawer)',
            backgroundColor: 'var(--bg-overlay)',
          }}
          onClick={onCloseMobile}
        >
          <div
            className="w-[85vw] max-w-[310px] h-full shadow-lg"
            onClick={(e) => e.stopPropagation()}
          >
            {sidebarContent}
          </div>
        </div>
      )}
    </>
  );
};
