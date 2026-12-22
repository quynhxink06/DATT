export type UserRole = 'student' | 'admin';

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  student_code: string | null;
  role: UserRole;
  is_active: boolean;
  created_at?: string | null;
  updated_at?: string | null;
  conversation_count?: number;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in?: number;
  user?: UserProfile;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  student_code?: string | null;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface AcademicFilters {
  topic_slug: string | null;
  academic_year: string | null;
  cohort: string | null;
  year: number | null;
  min_year: number | null;
}

export const EMPTY_FILTERS: AcademicFilters = {
  topic_slug: null,
  academic_year: null,
  cohort: null,
  year: null,
  min_year: null,
};

export interface Citation {
  index?: number;
  doc_id?: string;
  chunk_id?: string;
  title?: string | null;
  source_title?: string | null;
  target_title?: string | null;
  topic_slug?: string | null;
  year?: number | string | null;
  academic_year?: string | null;
  cohorts?: string[];
  document_number?: string | null;
  heading_path?: string | null;
  source_page_url?: string | null;
  target_url?: string | null;
  docx_path?: string | null;
  score?: number | null;
  snippet?: string | null;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  filters?: Partial<AcademicFilters> & Record<string, unknown> | null;
  model_used?: string | null;
  mode?: string | null;
  history_messages_used?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  created_at?: string | null;
}

export interface ConversationSummary {
  id: string;
  user_id: string;
  title: string;
  created_at?: string | null;
  updated_at?: string | null;
  message_count?: number;
}

export interface ConversationListResponse {
  items: ConversationSummary[];
  total: number;
  limit?: number;
  offset?: number;
}

export interface ConversationMessagesResponse {
  conversation: ConversationSummary & {
    user_email?: string | null;
    user_full_name?: string | null;
    user_student_code?: string | null;
    user?: {
      id?: string;
      email?: string;
      full_name?: string;
      student_code?: string | null;
    } | null;
  };
  messages: ChatMessage[];
}

export interface ChatRequestPayload {
  conversation_id?: string | null;
  message: string;
  top_k?: number;
  topic_slug?: string | null;
  year?: number | null;
  min_year?: number | null;
  academic_year?: string | null;
  cohort?: string | null;
  dense_only?: boolean;
  include_history?: boolean;
  history_limit?: number;
}

export interface ChatResponse {
  conversation_id: string;
  conversation?: ConversationSummary;
  answer: string;
  mode?: string;
  model_used?: string | null;
  history_messages_used?: number | null;
  history_limit?: number | null;
  citations: Citation[];
  user_message?: ChatMessage;
  assistant_message?: ChatMessage;
  generation?: {
    mode?: string;
    model_used?: string;
    prompt_tokens?: number | null;
    completion_tokens?: number | null;
    ttft_ms?: number;
    total_ms?: number;
    vertex_configured?: boolean;
    fallback_reason?: string | null;
    history_messages_used?: number | null;
    agent?: Record<string, unknown>;
  };
  retrieval?: {
    collection?: string;
    search_mode?: string;
    top_k?: number;
    total_hits?: number;
    took_ms?: number;
    history_messages_used?: number | null;
    grounding?: {
      is_grounded?: boolean;
      reason?: string;
      keyword_overlap_ratio?: number;
    };
    filters?: Record<string, unknown>;
  };
}

export interface AdminOverview {
  users: number;
  active_users: number;
  inactive_users?: number;
  admin_users?: number;
  student_users?: number;
  conversations: number;
  messages: number;
  qdrant_points: number;
  vertex_ai:
    | string
    | boolean
    | {
        status?: string;
        configured?: boolean;
        mode?: string;
        model?: string;
        auth_method?: string;
        project_id?: string | null;
        location?: string;
      };
  qdrant_details?: {
    connected?: boolean;
    collection?: string;
    exists?: boolean;
    collection_exists?: boolean;
    points_count?: number;
    status?: string;
    error?: string | null;
  };
  vertex_ai_details?: {
    status?: string;
    configured?: boolean;
    auth_method?: string;
    project_id?: string | null;
    location?: string;
    model?: string;
    mock_fallback_enabled?: boolean;
    credentials_file_exists?: boolean;
  };
}

export interface AdminUserListResponse {
  items: UserProfile[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminUpdateUserPayload {
  role?: UserRole;
  is_active?: boolean;
  full_name?: string;
  student_code?: string | null;
}

export interface AdminConversationItem extends ConversationSummary {
  user_email?: string | null;
  user_full_name?: string | null;
  user_student_code?: string | null;
  user?: {
    id?: string;
    email?: string;
    full_name?: string;
    student_code?: string | null;
  } | null;
}

export interface AdminConversationListResponse {
  items: AdminConversationItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface TopicOption {
  value: string;
  label: string;
  shortLabel: string;
}

export const TOPIC_OPTIONS: TopicOption[] = [
  { value: 'hoc-vu', label: 'Học vụ chung', shortLabel: 'Học vụ chung' },
  { value: 'quy-che-quy-dinh', label: 'Quy chế & Quy định', shortLabel: 'Quy chế' },
  { value: 'dang-ky-hoc-va-lich-hoc', label: 'Đăng ký học & Lịch học', shortLabel: 'Đăng ký & Lịch học' },
  { value: 'hoc-phi', label: 'Học phí & Miễn giảm', shortLabel: 'Học phí' },
  { value: 'tot-nghiep', label: 'Xét & Nhận bằng Tốt nghiệp', shortLabel: 'Tốt nghiệp' },
  { value: 'thi-va-danh-gia', label: 'Thi & Đánh giá kết quả', shortLabel: 'Thi & Đánh giá' },
  { value: 'hoc-bong', label: 'Học bổng', shortLabel: 'Học bổng' },
  { value: 'tuyen-sinh-sau-dai-hoc', label: 'Tuyển sinh & Sau đại học', shortLabel: 'Tuyển sinh / SĐH' },
];

export const ACADEMIC_YEAR_OPTIONS: string[] = [
  '2026-2027',
  '2025-2026',
  '2024-2025',
  '2023-2024',
  '2022-2023',
  '2021-2022',
  '2020-2021',
];

export const COHORT_UNDERGRAD_OPTIONS: string[] = [
  'K39',
  'K38',
  'K37',
  'K36',
  'K35',
  'K34',
  'K33',
  'K32',
];

export const COHORT_DEGREE_OPTIONS: { value: string; label: string }[] = [
  { value: 'dai_hoc_chinh_quy', label: 'Đại học chính quy' },
  { value: 'thac_si', label: 'Thạc sĩ' },
  { value: 'tien_si', label: 'Tiến sĩ' },
];

export const DOCUMENT_YEAR_OPTIONS: number[] = [2026, 2025, 2024, 2023, 2022, 2021, 2020];

export interface SuggestedQuestion {
  id: string;
  badge: string;
  emoji: string;
  question: string;
  topic_slug: string;
}

export const SUGGESTED_QUESTIONS: SuggestedQuestion[] = [
  {
    id: 'tuition',
    emoji: '💰',
    badge: 'Học phí & Miễn giảm',
    question:
      'Quy định mức thu học phí và hồ sơ xét miễn giảm học phí hệ đại học chính quy năm học mới nhất?',
    topic_slug: 'hoc-phi',
  },
  {
    id: 'graduation',
    emoji: '🎓',
    badge: 'Xét Tốt nghiệp',
    question:
      'Điều kiện xét tốt nghiệp đại học chính quy và thủ tục đăng ký nhận bằng tốt nghiệp gồm những gì?',
    topic_slug: 'tot-nghiep',
  },
  {
    id: 'registration',
    emoji: '📅',
    badge: 'Đăng ký học & Lịch học',
    question:
      'Quy định về đăng ký học phần, rút bớt học phần và xử lý khi trùng lịch học tại trường?',
    topic_slug: 'dang-ky-hoc-va-lich-hoc',
  },
  {
    id: 'scholarship',
    emoji: '🏆',
    badge: 'Học bổng',
    question:
      'Tiêu chuẩn điểm trung bình học tập và điểm rèn luyện để xét học bổng khuyến khích học tập?',
    topic_slug: 'hoc-bong',
  },
  {
    id: 'exam',
    emoji: '📝',
    badge: 'Thi & Đánh giá',
    question:
      'Quy định về điều kiện dự thi kết thúc học phần, vắng thi có lý do và phúc khảo bài thi?',
    topic_slug: 'thi-va-danh-gia',
  },
  {
    id: 'regulation',
    emoji: '📘',
    badge: 'Quy chế Đào tạo',
    question:
      'Quy định về cảnh báo học vụ, bảo lưu kết quả học tập và thời gian đào tạo tối đa theo tín chỉ?',
    topic_slug: 'quy-che-quy-dinh',
  },
];
