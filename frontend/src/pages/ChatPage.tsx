import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  BookOpen,
  Check,
  Copy,
  Database,
  GraduationCap,
  History,
  Menu,
  Moon,
  PanelLeftOpen,
  Plus,
  RefreshCw,
  RotateCcw,
  Send,
  SlidersHorizontal,
  Sun,
  X,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { AcademicFilterBar } from '../components/chat/AcademicFilterBar';
import { CitationCard } from '../components/chat/CitationCard';
import { ConversationSidebar } from '../components/chat/ConversationSidebar';
import { MarkdownAnswerRenderer } from '../components/chat/MarkdownAnswerRenderer';
import { MockVertexBanner } from '../components/chat/MockVertexBanner';
import { ConfirmDialog } from '../components/common/ConfirmDialog';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { useToast } from '../contexts/ToastContext';
import {
  AcademicFilters,
  ChatMessage,
  ChatRequestPayload,
  ConversationSummary,
  EMPTY_FILTERS,
  SUGGESTED_QUESTIONS,
} from '../types/api';
import {
  countActiveFilters,
  describeActiveFilters,
  formatDateTimeFull,
  getFirstName,
  isMockMode,
} from '../utils/format';

interface FailedAttempt {
  payload: ChatRequestPayload;
  errorMessage: string;
}

export const ChatPage: React.FC = () => {
  const { user, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const params = useParams<{ conversationId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();

  const urlConversationId = params.conversationId || searchParams.get('c') || null;

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [isLoadingConvs, setIsLoadingConvs] = useState<boolean>(true);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(
    urlConversationId
  );
  const [activeTitle, setActiveTitle] = useState<string>('Tư vấn Học vụ AI');

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoadingMessages, setIsLoadingMessages] = useState<boolean>(false);

  const [filters, setFilters] = useState<AcademicFilters>({ ...EMPTY_FILTERS });
  const [inputText, setInputText] = useState<string>('');
  const [isSending, setIsSending] = useState<boolean>(false);
  const [progressPhase, setProgressPhase] = useState<1 | 2>(1);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [hasStreamOutput, setHasStreamOutput] = useState(false);
  const [failedAttempt, setFailedAttempt] = useState<FailedAttempt | null>(null);
  const [detectedMockMode, setDetectedMockMode] = useState<boolean>(false);

  const [mobileSidebarOpen, setMobileSidebarOpen] = useState<boolean>(false);
  const [desktopSidebarCollapsed, setDesktopSidebarCollapsed] = useState<boolean>(false);
  const [mobileFilterSheetOpen, setMobileFilterSheetOpen] = useState<boolean>(false);

  const [convToDelete, setConvToDelete] = useState<ConversationSummary | null>(null);
  const [isDeletingConv, setIsDeletingConv] = useState<boolean>(false);
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);

  const skipNextFetchRef = useRef<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  // Tải danh sách hội thoại của người dùng
  const loadConversations = useCallback(async () => {
    try {
      const res = await apiClient.listConversations({ limit: 100 });
      setConversations(res.items);
    } catch (err) {
      if (err instanceof ApiError && err.status !== 401) {
        showToast(err.message, 'error');
      }
    } finally {
      setIsLoadingConvs(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  // Đồng bộ URL -> activeConversationId và tải messages
  useEffect(() => {
    setActiveConversationId(urlConversationId);

    if (!urlConversationId) {
      setMessages([]);
      setActiveTitle('Cuộc trò chuyện mới');
      setFailedAttempt(null);
      return;
    }

    if (skipNextFetchRef.current === urlConversationId) {
      skipNextFetchRef.current = null;
      return;
    }

    let cancelled = false;
    setIsLoadingMessages(true);
    setFailedAttempt(null);

    apiClient
      .getConversationMessages(urlConversationId)
      .then((res) => {
        if (cancelled) return;
        setMessages(res.messages || []);
        if (res.conversation?.title) {
          setActiveTitle(res.conversation.title);
        }
        const hasMock = (res.messages || []).some(
          (m) => isMockMode(m.mode) || isMockMode(m.model_used)
        );
        if (hasMock) setDetectedMockMode(true);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 404) {
          showToast('Cuộc trò chuyện không tồn tại hoặc đã bị xóa.', 'warning');
          navigate('/', { replace: true });
        } else if (err instanceof ApiError && err.status !== 401) {
          showToast(err.message, 'error');
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoadingMessages(false);
      });

    return () => {
      cancelled = true;
    };
  }, [urlConversationId, navigate, showToast]);

  // Cuộn mượt xuống cuối khi có tin nhắn mới
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending, failedAttempt]);

  // Bộ đếm chuyển Pha 1 (0-1200ms) -> Pha 2 (>1200ms) khi đang chờ POST /api/chat
  useEffect(() => {
    if (!isSending) {
      setProgressPhase(1);
      return;
    }
    setProgressPhase(1);
    const timer = window.setTimeout(() => {
      setProgressPhase(2);
    }, 1200);
    return () => window.clearTimeout(timer);
  }, [isSending]);

  const syncUrlToConversation = useCallback(
    (id: string | null) => {
      if (!id) {
        if (params.conversationId) {
          navigate('/', { replace: false });
        } else {
          setSearchParams({}, { replace: false });
        }
      } else if (params.conversationId) {
        navigate(`/?c=${encodeURIComponent(id)}`, { replace: false });
      } else {
        setSearchParams({ c: id }, { replace: false });
      }
    },
    [navigate, params.conversationId, setSearchParams]
  );

  const handleNewChat = useCallback(() => {
    setActiveConversationId(null);
    setMessages([]);
    setActiveTitle('Cuộc trò chuyện mới');
    setFailedAttempt(null);
    syncUrlToConversation(null);
    window.setTimeout(() => textareaRef.current?.focus(), 50);
  }, [syncUrlToConversation]);

  const handleSelectConversation = useCallback(
    (id: string) => {
      if (id === activeConversationId) return;
      syncUrlToConversation(id);
    },
    [activeConversationId, syncUrlToConversation]
  );

  const executeSendPayload = useCallback(
    async (payload: ChatRequestPayload, skipOptimisticAppend = false) => {
      if (isSending) return;

      const tempUserMsgId = `temp-user-${Date.now()}`;
      if (!skipOptimisticAppend) {
        const optimisticUserMessage: ChatMessage = {
          id: tempUserMsgId,
          conversation_id: payload.conversation_id || 'pending',
          role: 'user',
          content: payload.message,
          filters: {
            topic_slug: payload.topic_slug ?? null,
            academic_year: payload.academic_year ?? null,
            cohort: payload.cohort ?? null,
            year: payload.year ?? null,
            min_year: payload.min_year ?? null,
          },
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, optimisticUserMessage]);
      }

      setFailedAttempt(null);
      setIsSending(true);
      setStreamStatus(null);
      setHasStreamOutput(false);
      const tempAssistantId = `temp-assistant-${Date.now()}`;
      let hasStreamed = false;

      try {
        const res = await apiClient.sendChatStream(payload, {
          onStatus: (status) => {
            if (status.stage === 'searching') setStreamStatus('Đang tra cứu tài liệu học vụ...');
          },
          onDelta: (text) => {
            hasStreamed = true;
            setHasStreamOutput(true);
            setStreamStatus(null);
            setMessages((prev) => {
              const existing = prev.find((message) => message.id === tempAssistantId);
              if (existing) return prev.map((message) => message.id === tempAssistantId
                ? { ...message, content: message.content + text } : message);
              return [...prev, {
                id: tempAssistantId,
                conversation_id: payload.conversation_id || 'pending',
                role: 'assistant',
                content: text,
                created_at: new Date().toISOString(),
              }];
            });
          },
        });
        const resolvedConvId = res.conversation_id;

        const isMock =
          isMockMode(res.mode) ||
          isMockMode(res.generation?.mode) ||
          isMockMode(res.model_used);
        if (isMock) setDetectedMockMode(true);

        const historyUsed =
          res.history_messages_used ??
          res.assistant_message?.history_messages_used ??
          res.generation?.history_messages_used ??
          res.retrieval?.history_messages_used ??
          null;

        const finalUserMsg: ChatMessage = res.user_message || {
          id: `u-${Date.now()}`,
          conversation_id: resolvedConvId,
          role: 'user',
          content: payload.message,
          created_at: new Date().toISOString(),
        };

        const finalAssistantMsg: ChatMessage = {
          ...(res.assistant_message || {
            id: `a-${Date.now()}`,
            conversation_id: resolvedConvId,
            role: 'assistant',
            content: res.answer,
            citations: res.citations || [],
            model_used: res.model_used || null,
            created_at: new Date().toISOString(),
          }),
          citations:
            res.assistant_message?.citations && res.assistant_message.citations.length > 0
              ? res.assistant_message.citations
              : res.citations || [],
          mode: res.mode || res.generation?.mode || null,
          history_messages_used: historyUsed,
        };

        setMessages((prev) => {
          const withoutTemp = prev.filter((m) => m.id !== tempAssistantId && (skipOptimisticAppend || m.id !== tempUserMsgId));
          if (skipOptimisticAppend) {
            return [...withoutTemp, finalAssistantMsg];
          }
          return [...withoutTemp, finalUserMsg, finalAssistantMsg];
        });

        if (res.conversation) {
          setActiveTitle(res.conversation.title);
          setConversations((prev) => {
            const others = prev.filter((c) => c.id !== res.conversation!.id);
            return [res.conversation!, ...others];
          });
        } else {
          void loadConversations();
        }

        if (!activeConversationId && resolvedConvId) {
          skipNextFetchRef.current = resolvedConvId;
          setActiveConversationId(resolvedConvId);
          setSearchParams({ c: resolvedConvId }, { replace: true });
        }
      } catch (err) {
        if (hasStreamed) setMessages((prev) => prev.filter((message) => message.id !== tempAssistantId));
        const errorMsg =
          err instanceof ApiError
            ? err.message
            : 'Không thể tổng hợp câu trả lời lúc này do máy chủ bận hoặc kết nối AI gián đoạn.';
        setFailedAttempt({
          payload,
          errorMessage: errorMsg,
        });
      } finally {
        setStreamStatus(null);
        setHasStreamOutput(false);
        setIsSending(false);
      }
    },
    [activeConversationId, isSending, loadConversations, setSearchParams]
  );

  const handleSendQuestion = useCallback(
    async (overrideText?: string, overrideFilters?: AcademicFilters) => {
      const text = (overrideText !== undefined ? overrideText : inputText).trim();
      if (!text || isSending) return;

      const activeF = overrideFilters || filters;
      const payload: ChatRequestPayload = {
        conversation_id: activeConversationId,
        message: text,
        top_k: 5,
        topic_slug: activeF.topic_slug,
        academic_year: activeF.academic_year,
        cohort: activeF.cohort,
        year: activeF.year,
        min_year: activeF.min_year,
        include_history: true,
        history_limit: 20,
      };

      if (overrideText === undefined) {
        setInputText('');
        if (textareaRef.current) {
          textareaRef.current.style.height = 'auto';
        }
      }

      await executeSendPayload(payload, false);
    },
    [activeConversationId, executeSendPayload, filters, inputText, isSending]
  );

  const handleRenameConversation = useCallback(
    async (convId: string, newTitle: string) => {
      try {
        const updated = await apiClient.renameConversation(convId, newTitle);
        setConversations((prev) =>
          prev.map((c) => (c.id === convId ? { ...c, title: updated.title } : c))
        );
        if (convId === activeConversationId) {
          setActiveTitle(updated.title);
        }
        showToast('Đã cập nhật tiêu đề cuộc trò chuyện.', 'success');
      } catch (err) {
        showToast(
          err instanceof ApiError ? err.message : 'Không thể đổi tên cuộc trò chuyện.',
          'error'
        );
      }
    },
    [activeConversationId, showToast]
  );

  const handleConfirmDeleteConversation = async () => {
    if (!convToDelete) return;
    setIsDeletingConv(true);
    try {
      await apiClient.deleteConversation(convToDelete.id);
      setConversations((prev) => prev.filter((c) => c.id !== convToDelete.id));
      showToast('Đã xóa cuộc trò chuyện.', 'success');
      if (convToDelete.id === activeConversationId) {
        handleNewChat();
      }
      setConvToDelete(null);
    } catch (err) {
      showToast(
        err instanceof ApiError ? err.message : 'Không thể xóa cuộc trò chuyện.',
        'error'
      );
    } finally {
      setIsDeletingConv(false);
    }
  };

  const handleCitationAnchorClick = (messageId: string, citationIndex: number) => {
    const el = document.getElementById(`citation-${messageId}-${citationIndex}`);
    if (!el) return;
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    el.classList.remove('citation-highlight-flash');
    void el.offsetWidth; // trigger reflow
    el.classList.add('citation-highlight-flash');
  };

  const handleCopyAnswer = async (messageId: string, content: string) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedMessageId(messageId);
      window.setTimeout(() => {
        setCopiedMessageId((prev) => (prev === messageId ? null : prev));
      }, 2000);
    } catch {
      showToast('Không thể sao chép tự động trên trình duyệt này.', 'warning');
    }
  };

  const activeFilterCount = countActiveFilters(filters);
  const activeChips = useMemo(() => describeActiveFilters(filters), [filters]);

  if (!user) return null;

  return (
    <div
      className="h-[100dvh] flex overflow-hidden"
      style={{ backgroundColor: 'var(--bg-app)' }}
    >
      {/* Left Conversation History Sidebar */}
      <ConversationSidebar
        conversations={conversations}
        activeConversationId={activeConversationId}
        isLoading={isLoadingConvs}
        user={user}
        mobileOpen={mobileSidebarOpen}
        desktopCollapsed={desktopSidebarCollapsed}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onToggleDesktopCollapse={() => setDesktopSidebarCollapsed((prev) => !prev)}
        onSelectConversation={handleSelectConversation}
        onNewChat={handleNewChat}
        onRenameConversation={handleRenameConversation}
        onRequestDeleteConversation={(conv) => setConvToDelete(conv)}
        onLogout={() => logout('Đã đăng xuất khỏi hệ thống.')}
      />

      {/* Right Main Chat Workspace */}
      <div className="flex-1 flex flex-col min-w-0 h-[100dvh]">
        {/* Topbar */}
        <header
          className="h-[52px] sm:h-14 px-3 sm:px-5 flex items-center justify-between gap-2 shrink-0"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderBottom: '1px solid var(--border-default)',
          }}
        >
          <div className="flex items-center gap-2 min-w-0">
            {/* Mobile Hamburger */}
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              aria-label="Mở lịch sử hội thoại"
              className="lg:hidden w-10 h-10 rounded-[10px] flex items-center justify-center shrink-0"
              style={{ color: 'var(--text-primary)' }}
            >
              <Menu className="w-5 h-5" />
            </button>

            {/* Desktop Expand Sidebar Button when collapsed */}
            {desktopSidebarCollapsed && (
              <button
                type="button"
                onClick={() => setDesktopSidebarCollapsed(false)}
                aria-label="Mở thanh bên lịch sử"
                className="hidden lg:flex w-9 h-9 rounded-lg items-center justify-center shrink-0 hover:bg-[var(--bg-surface-subtle)]"
                style={{ color: 'var(--text-secondary)' }}
              >
                <PanelLeftOpen className="w-4 h-4" />
              </button>
            )}

            <h1
              className="text-sm sm:text-base font-semibold truncate"
              style={{ color: 'var(--text-primary)' }}
              title={activeConversationId ? activeTitle : 'Tư vấn Học vụ AI'}
            >
              {activeConversationId ? activeTitle : 'Tư vấn Học vụ AI'}
            </h1>
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            {/* Corpus Status Badge on Desktop */}
            <span
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
              style={{
                backgroundColor: 'var(--status-success-bg)',
                color: 'var(--status-success-text)',
                border: '1px solid var(--status-success-border)',
              }}
            >
              <Database className="w-3.5 h-3.5" />
              <span>Kho văn bản TLU trực tuyến</span>
            </span>

            {/* Mobile Filter Quick Trigger */}
            <button
              type="button"
              onClick={() => setMobileFilterSheetOpen(true)}
              aria-label="Mở bộ lọc học vụ"
              className="md:hidden inline-flex items-center gap-1 h-9 px-2.5 rounded-[9px] text-xs font-semibold"
              style={{
                backgroundColor:
                  activeFilterCount > 0
                    ? 'var(--brand-primary-soft)'
                    : 'var(--bg-surface-subtle)',
                color:
                  activeFilterCount > 0 ? 'var(--brand-primary)' : 'var(--text-secondary)',
                border: `1px solid ${
                  activeFilterCount > 0
                    ? 'var(--brand-primary-border)'
                    : 'var(--border-default)'
                }`,
              }}
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              {activeFilterCount > 0 && <span>{activeFilterCount}</span>}
            </button>

            {/* Mobile New Chat Button */}
            <button
              type="button"
              onClick={handleNewChat}
              aria-label="Tạo cuộc trò chuyện mới"
              className="lg:hidden w-9 h-9 rounded-[9px] flex items-center justify-center text-white"
              style={{ backgroundColor: 'var(--brand-primary)' }}
            >
              <Plus className="w-4 h-4" />
            </button>

            {/* Theme Toggle */}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối'}
              className="hidden sm:flex w-9 h-9 rounded-[9px] items-center justify-center transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface-subtle)',
                color: 'var(--text-secondary)',
                border: '1px solid var(--border-default)',
              }}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        {/* Academic Filter Bar */}
        <AcademicFilterBar
          filters={filters}
          onChange={setFilters}
          hasStudentCode={Boolean(user.student_code)}
          externalSheetOpen={mobileFilterSheetOpen}
          onExternalSheetOpenChange={setMobileFilterSheetOpen}
        />

        {/* Mock Vertex AI Banner (chỉ hiện khi phát hiện phản hồi ở chế độ mock) */}
        <MockVertexBanner visible={detectedMockMode} />

        {/* Message Stream Viewport */}
        <main className="flex-1 overflow-y-auto px-3 sm:px-5 py-5">
          <div className="max-w-[820px] mx-auto">
            {isLoadingMessages ? (
              <div className="space-y-5 py-4" aria-label="Đang tải nội dung hội thoại">
                <div className="flex justify-end">
                  <div className="w-2/3 sm:w-1/2 h-14 rounded-2xl tlu-skeleton" />
                </div>
                <div className="space-y-2.5">
                  <div className="w-36 h-5 rounded tlu-skeleton" />
                  <div className="w-full h-28 rounded-2xl tlu-skeleton" />
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="h-28 rounded-xl tlu-skeleton" />
                    <div className="h-28 rounded-xl tlu-skeleton" />
                  </div>
                </div>
              </div>
            ) : messages.length === 0 && !isSending ? (
              /* Welcome Empty State + 6 TLU Suggested Questions */
              <div className="py-4 sm:py-8">
                <div className="text-center max-w-xl mx-auto">
                  <div
                    className="w-12 h-12 rounded-full mx-auto flex items-center justify-center mb-4"
                    style={{
                      backgroundColor: 'var(--brand-primary-soft)',
                      color: 'var(--brand-primary)',
                      border: '1px solid var(--brand-primary-border)',
                    }}
                  >
                    <GraduationCap className="w-6 h-6" />
                  </div>
                  <h2
                    className="text-xl sm:text-2xl font-bold tracking-tight"
                    style={{ color: 'var(--text-primary)' }}
                  >
                    Xin chào {getFirstName(user.full_name)}, tôi có thể hỗ trợ học vụ gì cho bạn?
                  </h2>
                  <p
                    className="mt-2 text-sm leading-relaxed"
                    style={{ color: 'var(--text-secondary)' }}
                  >
                    Tra cứu quy chế đào tạo, học phí, học bổng, đăng ký tín chỉ và xét tốt nghiệp
                    từ kho văn bản chính thức của Trường Đại học Thăng Long.
                  </p>
                </div>

                <div className="mt-7 grid grid-cols-1 md:grid-cols-2 gap-3">
                  {SUGGESTED_QUESTIONS.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        const nextFilters: AcademicFilters = {
                          ...filters,
                          topic_slug: item.topic_slug,
                        };
                        setFilters(nextFilters);
                        void handleSendQuestion(item.question, nextFilters);
                      }}
                      className="text-left p-4 rounded-[12px] transition-all hover:-translate-y-0.5 shadow-xs group"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        border: '1px solid var(--border-default)',
                      }}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1.5">
                        <span
                          className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold"
                          style={{
                            backgroundColor: 'var(--bg-surface-subtle)',
                            color: 'var(--text-brand)',
                          }}
                        >
                          <span>{item.emoji}</span>
                          <span>{item.badge}</span>
                        </span>
                      </div>
                      <p
                        className="text-[13.5px] leading-snug font-medium group-hover:underline"
                        style={{ color: 'var(--text-primary)' }}
                      >
                        {item.question}
                      </p>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              /* Message Turn List */
              <div className="space-y-6 pb-4">
                {messages.map((msg, msgIdx) => {
                  if (msg.role === 'user') {
                    return (
                      <div key={msg.id} className="flex flex-col items-end">
                        <div
                          className="max-w-[86%] sm:max-w-[78%] px-4 py-3 text-[15px] leading-relaxed shadow-xs whitespace-pre-wrap break-words"
                          style={{
                            backgroundColor: 'var(--bg-bubble-user)',
                            color: 'var(--text-bubble-user)',
                            borderRadius: '16px 16px 4px 16px',
                          }}
                        >
                          {msg.content}
                        </div>
                        {msg.created_at && (
                          <span
                            className="mt-1 text-[11px]"
                            style={{ color: 'var(--text-tertiary)' }}
                          >
                            {formatDateTimeFull(msg.created_at)}
                          </span>
                        )}
                      </div>
                    );
                  }

                  const citations = msg.citations || [];
                  const validCitationIndices = new Set<number>(
                    citations.map((c, idx) => c.index ?? idx + 1)
                  );
                  const msgIsMock = isMockMode(msg.mode) || isMockMode(msg.model_used);
                  const previousUserQuestion =
                    msgIdx > 0 && messages[msgIdx - 1]?.role === 'user'
                      ? messages[msgIdx - 1].content
                      : '';

                  return (
                    <div key={msg.id} className="w-full">
                      {/* Assistant Header */}
                      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <div
                            className="w-6 h-6 rounded-md flex items-center justify-center text-[10px] font-bold text-white"
                            style={{ backgroundColor: 'var(--brand-primary)' }}
                          >
                            TLU
                          </div>
                          <span
                            className="text-xs font-semibold"
                            style={{ color: 'var(--text-primary)' }}
                          >
                            Trợ lý Học vụ
                          </span>

                          {msgIsMock && (
                            <span
                              className="px-2 py-0.5 rounded-full text-[11px] font-medium"
                              style={{
                                backgroundColor: 'var(--status-warning-bg)',
                                color: 'var(--status-warning-text)',
                                border: '1px solid var(--status-warning-border)',
                              }}
                            >
                              Chế độ thử nghiệm
                            </span>
                          )}

                          {typeof msg.history_messages_used === 'number' &&
                            msg.history_messages_used > 0 && (
                              <span
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium"
                                style={{
                                  backgroundColor: 'var(--bg-surface-subtle)',
                                  color: 'var(--text-secondary)',
                                  border: '1px solid var(--border-default)',
                                }}
                                title="Số tin nhắn lịch sử hội thoại gần nhất được nạp vào ngữ cảnh trả lời"
                              >
                                <History className="w-3 h-3" />
                                <span>
                                  Ngữ cảnh: {Math.min(msg.history_messages_used, 20)} tin gần nhất
                                </span>
                              </span>
                            )}
                        </div>

                        <button
                          type="button"
                          onClick={() => void handleCopyAnswer(msg.id, msg.content)}
                          aria-label="Sao chép câu trả lời"
                          className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs transition-colors hover:bg-[var(--bg-surface-subtle)]"
                          style={{ color: 'var(--text-secondary)' }}
                        >
                          {copiedMessageId === msg.id ? (
                            <>
                              <Check className="w-3.5 h-3.5" />
                              <span>Đã chép</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5" />
                              <span>Sao chép</span>
                            </>
                          )}
                        </button>
                      </div>

                      {/* Assistant Markdown Answer Bubble */}
                      <div
                        className="rounded-[14px] p-4 sm:p-5 shadow-xs"
                        style={{
                          backgroundColor: 'var(--bg-bubble-ai)',
                          border: '1px solid var(--border-bubble-ai)',
                        }}
                      >
                        <MarkdownAnswerRenderer
                          content={msg.content}
                          availableCitationIndices={validCitationIndices}
                          onCitationClick={(idx) => handleCitationAnchorClick(msg.id, idx)}
                        />

                        {/* Empty Citations Filter Reset Suggestion */}
                        {citations.length === 0 &&
                          activeFilterCount > 0 &&
                          previousUserQuestion && (
                            <div
                              className="mt-4 p-3 rounded-[10px] flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 text-xs"
                              style={{
                                backgroundColor: 'var(--bg-surface-subtle)',
                                border: '1px solid var(--border-default)',
                              }}
                            >
                              <span style={{ color: 'var(--text-secondary)' }}>
                                Bộ lọc hiện tại (Khóa / Năm học / Chủ đề) có thể quá hẹp so với văn
                                bản chung toàn trường.
                              </span>
                              <button
                                type="button"
                                onClick={() => {
                                  const resetF = { ...EMPTY_FILTERS };
                                  setFilters(resetF);
                                  void handleSendQuestion(previousUserQuestion, resetF);
                                }}
                                className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg font-semibold shrink-0"
                                style={{
                                  backgroundColor: 'var(--brand-primary-soft)',
                                  color: 'var(--brand-primary)',
                                  border: '1px solid var(--brand-primary-border)',
                                }}
                              >
                                <RotateCcw className="w-3.5 h-3.5" />
                                <span>Thử tìm lại không giới hạn bộ lọc</span>
                              </button>
                            </div>
                          )}
                      </div>

                      {/* Citations Section */}
                      {citations.length > 0 && (
                        <section className="mt-3" aria-label="Nguồn văn bản đối chiếu">
                          <div className="flex items-center gap-1.5 mb-2">
                            <BookOpen
                              className="w-3.5 h-3.5"
                              style={{ color: 'var(--text-link)' }}
                            />
                            <h3
                              className="text-[11.5px] font-bold tracking-wider uppercase"
                              style={{ color: 'var(--text-secondary)' }}
                            >
                              Nguồn văn bản đối chiếu ({citations.length} tài liệu)
                            </h3>
                          </div>
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                            {citations.map((cit, idx) => (
                              <CitationCard
                                key={`${msg.id}-cit-${cit.chunk_id || idx}`}
                                citation={cit}
                                fallbackIndex={idx + 1}
                                messageId={msg.id}
                              />
                            ))}
                          </div>
                        </section>
                      )}
                    </div>
                  );
                })}

                {/* Two-Phase RAG Retrieval Progress Indicator */}
                {isSending && !hasStreamOutput && (
                  <div className="w-full" role="status" aria-live="polite">
                    <div className="flex items-center gap-2 mb-2">
                      <span
                        className="w-2.5 h-2.5 rounded-full animate-ping"
                        style={{ backgroundColor: 'var(--brand-primary)' }}
                      />
                      <span
                        className="text-xs font-medium"
                        style={{ color: 'var(--text-secondary)' }}
                      >
                        {streamStatus || (progressPhase === 1
                          ? `Đang truy xuất văn bản học vụ từ kho Qdrant${
                              activeChips.length > 0
                                ? ` (${activeChips.map((c) => c.label).join(' · ')})`
                                : ''
                            }...`
                          : 'Đang đối chiếu điều khoản & tổng hợp câu trả lời...')}
                      </span>
                    </div>

                    {progressPhase === 2 && !streamStatus && (
                      <div
                        className="rounded-[14px] p-4 sm:p-5 space-y-2.5"
                        style={{
                          backgroundColor: 'var(--bg-surface)',
                          border: '1px solid var(--border-default)',
                        }}
                      >
                        <div className="h-4 w-11/12 rounded tlu-skeleton" />
                        <div className="h-4 w-4/5 rounded tlu-skeleton" />
                        <div className="h-4 w-3/5 rounded tlu-skeleton" />
                        <div className="pt-2 grid grid-cols-1 md:grid-cols-2 gap-2.5">
                          <div className="h-20 rounded-lg tlu-skeleton" />
                          <div className="h-20 rounded-lg tlu-skeleton" />
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Failed Request Recovery Box (500/502/504/Network) */}
                {failedAttempt && !isSending && (
                  <div
                    role="alert"
                    className="rounded-[12px] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    style={{
                      backgroundColor: 'var(--status-danger-bg)',
                      border: '1px solid var(--status-danger-border)',
                      color: 'var(--status-danger-text)',
                    }}
                  >
                    <div className="flex items-start gap-2.5 text-sm">
                      <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                      <div>
                        <p className="font-semibold">
                          Không thể tổng hợp câu trả lời lúc này
                        </p>
                        <p className="text-xs opacity-90 mt-0.5">{failedAttempt.errorMessage}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => void executeSendPayload(failedAttempt.payload, true)}
                      className="inline-flex items-center justify-center gap-1.5 px-3.5 h-9 rounded-[9px] text-xs font-semibold text-white shrink-0"
                      style={{ backgroundColor: 'var(--status-danger-solid)' }}
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                      <span>Thử gửi lại</span>
                    </button>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>
            )}
          </div>
        </main>

        {/* Bottom Chat Composer */}
        <footer
          className="px-3 sm:px-5 pt-2 pb-3 shrink-0"
          style={{
            backgroundColor: 'var(--bg-app)',
            borderTop: '1px solid var(--border-subtle)',
          }}
        >
          <div className="max-w-[820px] mx-auto">
            {/* Active Filter Pill Reminder right above input */}
            {activeChips.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 mb-1.5 text-xs">
                <span style={{ color: 'var(--text-tertiary)' }}>Đang áp dụng lọc:</span>
                {activeChips.map((chip) => (
                  <span
                    key={chip.key}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-medium"
                    style={{
                      backgroundColor: 'var(--brand-primary-soft)',
                      color: 'var(--brand-primary)',
                      border: '1px solid var(--brand-primary-border)',
                    }}
                  >
                    <span>{chip.label}</span>
                    <button
                      type="button"
                      onClick={() => setFilters((prev) => ({ ...prev, [chip.key]: null }))}
                      aria-label={`Xóa bộ lọc ${chip.label}`}
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSendQuestion();
              }}
              className="rounded-[14px] p-2 flex items-end gap-2 shadow-sm transition-shadow"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-strong)',
              }}
            >
              <textarea
                ref={textareaRef}
                rows={1}
                value={inputText}
                disabled={isSending}
                onChange={(e) => {
                  setInputText(e.target.value);
                  e.target.style.height = 'auto';
                  e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void handleSendQuestion();
                  }
                }}
                placeholder="Nhập câu hỏi học vụ của bạn (Enter để gửi, Shift+Enter xuống dòng)..."
                aria-label="Nhập câu hỏi học vụ"
                className="flex-1 max-h-40 min-h-[40px] px-2.5 py-2 bg-transparent resize-none text-[16px] sm:text-[15px] leading-normal focus:outline-none focus:shadow-none disabled:opacity-60"
                style={{ color: 'var(--text-primary)' }}
              />

              <button
                type="submit"
                disabled={isSending || !inputText.trim()}
                aria-label="Gửi câu hỏi"
                className="h-10 px-4 rounded-[10px] text-sm font-semibold text-white inline-flex items-center justify-center gap-1.5 shrink-0 transition-colors disabled:opacity-45"
                style={{ backgroundColor: 'var(--brand-primary)' }}
              >
                <Send className="w-4 h-4" />
                <span className="hidden sm:inline">Gửi</span>
              </button>
            </form>

            <p
              className="mt-1.5 text-center text-[11px] leading-snug"
              style={{ color: 'var(--text-tertiary)' }}
            >
              Trợ lý AI trích xuất từ văn bản thanglong.edu.vn. Hãy đối chiếu tệp gốc trước khi nộp
              hồ sơ chính thức.
            </p>
          </div>
        </footer>
      </div>

      {/* Delete Conversation Confirm Modal */}
      <ConfirmDialog
        open={Boolean(convToDelete)}
        title="Xóa cuộc trò chuyện này?"
        description={
          <span>
            Cuộc trò chuyện{' '}
            <strong style={{ color: 'var(--text-primary)' }}>
              “{convToDelete?.title}”
            </strong>{' '}
            và toàn bộ lịch sử tin nhắn sẽ bị xóa vĩnh viễn không thể khôi phục.
          </span>
        }
        cancelLabel="Hủy bỏ"
        confirmLabel="Xóa hội thoại"
        variant="danger"
        isSubmitting={isDeletingConv}
        onCancel={() => setConvToDelete(null)}
        onConfirm={() => void handleConfirmDeleteConversation()}
      />
    </div>
  );
};
