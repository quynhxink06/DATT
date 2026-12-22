import {
  AdminConversationListResponse,
  AdminOverview,
  AdminUpdateUserPayload,
  AdminUserListResponse,
  AuthResponse,
  ChatRequestPayload,
  ChatResponse,
  ConversationListResponse,
  ConversationMessagesResponse,
  ConversationSummary,
  LoginPayload,
  RegisterPayload,
  UserProfile,
} from '../types/api';

const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');

const TOKEN_STORAGE_KEY = 'tlu_access_token';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

type UnauthorizedListener = () => void;
const unauthorizedListeners = new Set<UnauthorizedListener>();

export function onUnauthorized(listener: UnauthorizedListener): () => void {
  unauthorizedListeners.add(listener);
  return () => {
    unauthorizedListeners.delete(listener);
  };
}

function notifyUnauthorized(): void {
  unauthorizedListeners.forEach((fn) => fn());
}

export class ApiError extends Error {
  public readonly status: number;
  public readonly detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

function extractErrorMessage(payload: unknown, fallbackStatus: number): string {
  if (!payload) {
    return `Yêu cầu thất bại (mã lỗi ${fallbackStatus}).`;
  }
  if (typeof payload === 'string') {
    return payload;
  }
  if (typeof payload === 'object') {
    const obj = payload as Record<string, unknown>;
    if (typeof obj.detail === 'string') {
      return obj.detail;
    }
    if (Array.isArray(obj.detail)) {
      const msgs = obj.detail
        .map((item) => {
          if (item && typeof item === 'object' && 'msg' in item) {
            return String((item as Record<string, unknown>).msg);
          }
          return null;
        })
        .filter(Boolean);
      if (msgs.length > 0) return msgs.join('; ');
    }
    if (typeof obj.message === 'string') {
      return obj.message;
    }
  }
  return `Yêu cầu thất bại (mã lỗi ${fallbackStatus}).`;
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  skipAuthRedirect?: boolean;
}

async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, skipAuthRedirect = false, headers: customHeaders, ...rest } = options;

  const headers = new Headers(customHeaders);
  const token = getStoredToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (body !== undefined && !(body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;

  let response: Response;
  try {
    response = await fetch(url, {
      ...rest,
      headers,
      body:
        body === undefined
          ? undefined
          : body instanceof FormData
            ? body
            : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      'Không thể kết nối tới máy chủ. Vui lòng kiểm tra kết nối mạng hoặc dịch vụ Backend.',
      0
    );
  }

  let parsed: unknown = null;
  const contentType = response.headers.get('content-type') || '';
  if (response.status !== 204) {
    if (contentType.includes('application/json')) {
      try {
        parsed = await response.json();
      } catch {
        parsed = null;
      }
    } else {
      try {
        parsed = await response.text();
      } catch {
        parsed = null;
      }
    }
  }

  if (!response.ok) {
    if (response.status === 401 && !skipAuthRedirect && token) {
      setStoredToken(null);
      notifyUnauthorized();
    }
    const msg = extractErrorMessage(parsed, response.status);
    throw new ApiError(msg, response.status, parsed);
  }

  return parsed as T;
}

function buildQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== '') {
      sp.set(key, String(val));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

export const apiClient = {
  // --- Auth ---
  login(payload: LoginPayload): Promise<AuthResponse> {
    return apiRequest<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: payload,
      skipAuthRedirect: true,
    });
  },

  register(payload: RegisterPayload): Promise<AuthResponse> {
    return apiRequest<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: payload,
      skipAuthRedirect: true,
    });
  },

  getMe(): Promise<UserProfile> {
    return apiRequest<UserProfile>('/api/auth/me', {
      method: 'GET',
    });
  },

  // --- Conversations & RAG Chat ---
  async listConversations(params?: {
    q?: string;
    limit?: number;
    offset?: number;
  }): Promise<ConversationListResponse> {
    const query = buildQuery({
      q: params?.q,
      limit: params?.limit ?? 100,
      offset: params?.offset ?? 0,
    });
    const res = await apiRequest<ConversationListResponse | ConversationSummary[]>(
      `/api/conversations${query}`
    );
    if (Array.isArray(res)) {
      return { items: res, total: res.length };
    }
    return {
      items: Array.isArray(res?.items) ? res.items : [],
      total: typeof res?.total === 'number' ? res.total : (res?.items?.length ?? 0),
      limit: res?.limit,
      offset: res?.offset,
    };
  },

  createConversation(title?: string | null): Promise<ConversationSummary> {
    return apiRequest<ConversationSummary>('/api/conversations', {
      method: 'POST',
      body: { title: title ?? null },
    });
  },

  getConversationMessages(conversationId: string): Promise<ConversationMessagesResponse> {
    return apiRequest<ConversationMessagesResponse>(
      `/api/conversations/${encodeURIComponent(conversationId)}/messages`
    );
  },

  renameConversation(conversationId: string, title: string): Promise<ConversationSummary> {
    return apiRequest<ConversationSummary>(
      `/api/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: 'PATCH',
        body: { title },
      }
    );
  },

  deleteConversation(conversationId: string): Promise<{ status: string; id: string }> {
    return apiRequest<{ status: string; id: string }>(
      `/api/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: 'DELETE',
      }
    );
  },

  sendChat(payload: ChatRequestPayload): Promise<ChatResponse> {
    return apiRequest<ChatResponse>('/api/chat', {
      method: 'POST',
      body: payload,
    });
  },

  async sendChatStream(
    payload: ChatRequestPayload,
    handlers: {
      onStatus?: (status: { stage: string; queries?: string[] }) => void;
      onDelta?: (text: string) => void;
    } = {}
  ): Promise<ChatResponse> {
    const token = getStoredToken();
    const headers = new Headers({ 'Content-Type': 'application/json' });
    if (token) headers.set('Authorization', `Bearer ${token}`);
    let response: Response;
    try {
      response = await fetch(`${API_BASE_URL}/api/chat/stream`, {
        method: 'POST', headers, body: JSON.stringify(payload),
      });
    } catch {
      throw new ApiError('Không thể kết nối tới máy chủ. Vui lòng kiểm tra kết nối mạng hoặc dịch vụ Backend.', 0);
    }
    if (response.status === 404 || response.status === 405 || !response.body) {
      return this.sendChat(payload);
    }
    if (!response.ok) {
      let parsed: unknown = null;
      try { parsed = await response.json(); } catch { /* response may not be JSON */ }
      if (response.status === 401 && token) { setStoredToken(null); notifyUnauthorized(); }
      throw new ApiError(extractErrorMessage(parsed, response.status), response.status, parsed);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let result: ChatResponse | null = null;
    const consume = (block: string) => {
      let event = 'message';
      const data: string[] = [];
      block.split(/\r?\n/).forEach((line) => {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
      });
      if (!data.length) return;
      let value: unknown;
      try { value = JSON.parse(data.join('\n')); } catch { throw new ApiError('Dữ liệu streaming không hợp lệ.', 0); }
      if (event === 'status' && value && typeof value === 'object') handlers.onStatus?.(value as { stage: string; queries?: string[] });
      else if (event === 'delta' && value && typeof value === 'object' && typeof (value as { text?: unknown }).text === 'string') handlers.onDelta?.((value as { text: string }).text);
      else if (event === 'done') result = value as ChatResponse;
      else if (event === 'error') {
        const detail = value && typeof value === 'object' ? (value as { detail?: unknown }).detail : value;
        throw new ApiError(extractErrorMessage({ detail }, 500), 500, value);
      }
    };
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      buffer = buffer.replace(/\r\n/g, '\n');
      let boundary = buffer.indexOf('\n\n');
      while (boundary >= 0) {
        consume(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 2);
        boundary = buffer.indexOf('\n\n');
      }
      if (done) break;
    }
    if (buffer.trim()) consume(buffer);
    if (!result) throw new ApiError('Luồng trả lời đã kết thúc mà không có kết quả hoàn tất.', 0);
    return result;
  },

  // --- Admin ---
  getAdminOverview(): Promise<AdminOverview> {
    return apiRequest<AdminOverview>('/api/admin/overview');
  },

  async listAdminUsers(params?: {
    q?: string;
    role?: string;
    is_active?: boolean | null;
    page?: number;
    page_size?: number;
  }): Promise<AdminUserListResponse> {
    const query = buildQuery({
      q: params?.q,
      role: params?.role,
      is_active: params?.is_active ?? undefined,
      page: params?.page ?? 1,
      page_size: params?.page_size ?? 20,
    });
    const res = await apiRequest<AdminUserListResponse | UserProfile[]>(
      `/api/admin/users${query}`
    );
    if (Array.isArray(res)) {
      return {
        items: res,
        total: res.length,
        page: 1,
        page_size: res.length || 20,
        total_pages: 1,
      };
    }
    return res;
  },

  updateAdminUser(userId: string, payload: AdminUpdateUserPayload): Promise<UserProfile> {
    return apiRequest<UserProfile>(`/api/admin/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  deleteAdminUser(userId: string): Promise<{ status: string; id: string }> {
    return apiRequest<{ status: string; id: string }>(
      `/api/admin/users/${encodeURIComponent(userId)}`,
      {
        method: 'DELETE',
      }
    );
  },

  async listAdminConversations(params?: {
    user_id?: string;
    q?: string;
    page?: number;
    page_size?: number;
  }): Promise<AdminConversationListResponse> {
    const query = buildQuery({
      user_id: params?.user_id,
      q: params?.q,
      page: params?.page ?? 1,
      page_size: params?.page_size ?? 20,
    });
    const res = await apiRequest<AdminConversationListResponse | ConversationSummary[]>(
      `/api/admin/conversations${query}`
    );
    if (Array.isArray(res)) {
      return {
        items: res,
        total: res.length,
        page: 1,
        page_size: res.length || 20,
        total_pages: 1,
      };
    }
    return res;
  },

  getAdminConversationMessages(conversationId: string): Promise<ConversationMessagesResponse> {
    return apiRequest<ConversationMessagesResponse>(
      `/api/admin/conversations/${encodeURIComponent(conversationId)}/messages`
    );
  },

  deleteAdminConversation(conversationId: string): Promise<{ status: string; id: string }> {
    return apiRequest<{ status: string; id: string }>(
      `/api/admin/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: 'DELETE',
      }
    );
  },
};
