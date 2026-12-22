import {
  AcademicFilters,
  COHORT_DEGREE_OPTIONS,
  ConversationSummary,
  TOPIC_OPTIONS,
} from '../types/api';

const numberFormatter = new Intl.NumberFormat('vi-VN');

export function formatNumberVi(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '0';
  return numberFormatter.format(value);
}

export function getInitials(fullName?: string | null): string {
  if (!fullName) return 'SV';
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'SV';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  const first = parts[0][0] ?? '';
  const last = parts[parts.length - 1][0] ?? '';
  return (first + last).toUpperCase();
}

export function getFirstName(fullName?: string | null): string {
  if (!fullName) return 'bạn';
  const cleaned = fullName.trim();
  if (!cleaned) return 'bạn';
  if (/^(quản trị|admin)/i.test(cleaned)) {
    return 'Quản trị viên';
  }
  const parts = cleaned.split(/\s+/).filter(Boolean);
  if (parts.length <= 2) return cleaned;
  if (parts.length <= 4) return parts.slice(-2).join(' ');
  return cleaned;
}

export function normalizeStudentCode(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return '';
  return trimmed.toUpperCase();
}

export function isMockMode(value?: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === 'boolean') return !value;
  if (typeof value === 'string') {
    const lower = value.toLowerCase();
    return (
      lower.includes('mock') ||
      lower === 'unconfigured' ||
      lower === 'false' ||
      lower === 'none'
    );
  }
  if (typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    if (typeof obj.configured === 'boolean') return !obj.configured;
    if (typeof obj.status === 'string') return isMockMode(obj.status);
    if (typeof obj.mode === 'string') return isMockMode(obj.mode);
  }
  return false;
}

export function isVertexConfigured(value?: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === 'boolean') return value;
  if (typeof value === 'string') {
    const lower = value.toLowerCase();
    return ['configured', 'ready', 'online', 'active', 'vertex_ai', 'vertex'].includes(lower);
  }
  if (typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    if (typeof obj.configured === 'boolean') return obj.configured;
    if (typeof obj.status === 'string') return isVertexConfigured(obj.status);
  }
  return false;
}

export function formatDateShort(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return new Intl.DateTimeFormat('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(d);
}

export function formatDateTimeFull(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  const time = new Intl.DateTimeFormat('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(d);
  const date = formatDateShort(iso);
  return `${time} ${date}`;
}

export function formatRelativeTimeVi(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  const diffMs = Date.now() - d.getTime();
  const diffSec = Math.floor(diffMs / 1000);

  if (diffSec < 60) return 'Vừa xong';
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin} phút trước`;
  const diffHour = Math.floor(diffMin / 60);
  if (diffHour < 24) return `${diffHour} giờ trước`;
  const diffDay = Math.floor(diffHour / 24);
  if (diffDay < 7) return `${diffDay} ngày trước`;
  return formatDateTimeFull(iso);
}

export interface ConversationGroup {
  label: string;
  items: ConversationSummary[];
}

export function groupConversationsByDate(items: ConversationSummary[]): ConversationGroup[] {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const sevenDaysAgo = startOfToday - 7 * 24 * 60 * 60 * 1000;
  const thirtyDaysAgo = startOfToday - 30 * 24 * 60 * 60 * 1000;

  const today: ConversationSummary[] = [];
  const last7Days: ConversationSummary[] = [];
  const last30Days: ConversationSummary[] = [];
  const older: ConversationSummary[] = [];

  for (const conv of items) {
    const raw = conv.updated_at || conv.created_at;
    const ts = raw ? new Date(raw).getTime() : 0;
    if (!ts || Number.isNaN(ts) || ts >= startOfToday) {
      today.push(conv);
    } else if (ts >= sevenDaysAgo) {
      last7Days.push(conv);
    } else if (ts >= thirtyDaysAgo) {
      last30Days.push(conv);
    } else {
      older.push(conv);
    }
  }

  const groups: ConversationGroup[] = [];
  if (today.length > 0) groups.push({ label: 'HÔM NAY', items: today });
  if (last7Days.length > 0) groups.push({ label: '7 NGÀY QUA', items: last7Days });
  if (last30Days.length > 0) groups.push({ label: '30 NGÀY QUA', items: last30Days });
  if (older.length > 0) groups.push({ label: 'CŨ HƠN', items: older });

  return groups;
}

export function getTopicLabel(slug?: string | null): string {
  if (!slug) return '';
  const found = TOPIC_OPTIONS.find((t) => t.value === slug);
  return found ? found.shortLabel : slug;
}

export function getCohortLabel(cohort?: string | null): string {
  if (!cohort) return '';
  const degree = COHORT_DEGREE_OPTIONS.find((d) => d.value === cohort);
  if (degree) return degree.label;
  return `Khóa ${cohort}`;
}

export function countActiveFilters(filters: AcademicFilters): number {
  let count = 0;
  if (filters.topic_slug) count += 1;
  if (filters.academic_year) count += 1;
  if (filters.cohort) count += 1;
  if (filters.year !== null || filters.min_year !== null) count += 1;
  return count;
}

export interface FilterChipDescriptor {
  key: keyof AcademicFilters;
  label: string;
}

export function describeActiveFilters(filters: AcademicFilters): FilterChipDescriptor[] {
  const chips: FilterChipDescriptor[] = [];
  if (filters.topic_slug) {
    chips.push({ key: 'topic_slug', label: getTopicLabel(filters.topic_slug) });
  }
  if (filters.academic_year) {
    chips.push({ key: 'academic_year', label: `Năm học ${filters.academic_year}` });
  }
  if (filters.cohort) {
    chips.push({ key: 'cohort', label: getCohortLabel(filters.cohort) });
  }
  if (filters.year !== null) {
    chips.push({ key: 'year', label: `Năm VB ${filters.year}` });
  } else if (filters.min_year !== null) {
    chips.push({ key: 'min_year', label: `Từ ${filters.min_year} trở lại đây` });
  }
  return chips;
}
