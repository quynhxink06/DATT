import React, { useEffect, useState } from 'react';
import { RotateCcw, SlidersHorizontal, Sparkles, X } from 'lucide-react';
import {
  ACADEMIC_YEAR_OPTIONS,
  AcademicFilters,
  COHORT_DEGREE_OPTIONS,
  COHORT_UNDERGRAD_OPTIONS,
  DOCUMENT_YEAR_OPTIONS,
  EMPTY_FILTERS,
  TOPIC_OPTIONS,
} from '../../types/api';
import { countActiveFilters, describeActiveFilters } from '../../utils/format';

interface AcademicFilterBarProps {
  filters: AcademicFilters;
  onChange: (next: AcademicFilters) => void;
  hasStudentCode?: boolean;
  externalSheetOpen?: boolean;
  onExternalSheetOpenChange?: (open: boolean) => void;
}

export const AcademicFilterBar: React.FC<AcademicFilterBarProps> = ({
  filters,
  onChange,
  hasStudentCode = false,
  externalSheetOpen,
  onExternalSheetOpenChange,
}) => {
  const [internalSheetOpen, setInternalSheetOpen] = useState<boolean>(false);
  const [draftFilters, setDraftFilters] = useState<AcademicFilters>(filters);

  const isSheetOpen = externalSheetOpen !== undefined ? externalSheetOpen : internalSheetOpen;
  const setSheetOpen = (open: boolean) => {
    if (onExternalSheetOpenChange) {
      onExternalSheetOpenChange(open);
    } else {
      setInternalSheetOpen(open);
    }
  };

  useEffect(() => {
    if (isSheetOpen) {
      setDraftFilters(filters);
    }
  }, [isSheetOpen, filters]);

  const activeCount = countActiveFilters(filters);
  const activeChips = describeActiveFilters(filters);

  const handleRemoveChip = (key: keyof AcademicFilters) => {
    onChange({
      ...filters,
      [key]: null,
    });
  };

  const handleResetAll = () => {
    onChange({ ...EMPTY_FILTERS });
  };

  const toggleRecent2024 = () => {
    if (filters.min_year === 2024 && filters.year === null) {
      onChange({ ...filters, min_year: null });
    } else {
      onChange({ ...filters, min_year: 2024, year: null });
    }
  };

  const handleYearSelectChange = (raw: string) => {
    if (!raw) {
      onChange({ ...filters, year: null, min_year: null });
    } else if (raw === 'min:2024') {
      onChange({ ...filters, min_year: 2024, year: null });
    } else {
      const y = Number(raw);
      if (!Number.isNaN(y)) {
        onChange({ ...filters, year: y, min_year: null });
      }
    }
  };

  const currentYearSelectValue =
    filters.year !== null
      ? String(filters.year)
      : filters.min_year === 2024
        ? 'min:2024'
        : '';

  return (
    <>
      <section
        aria-label="Thanh bộ lọc học vụ"
        className="sticky top-0 w-full px-3 sm:px-5 py-2 transition-colors"
        style={{
          zIndex: 'var(--z-sticky)',
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-default)',
        }}
      >
        <div className="max-w-[820px] mx-auto">
          {/* Desktop Controls (>= 768px) */}
          <div className="hidden md:flex flex-wrap items-center gap-2">
            {/* Chủ đề */}
            <select
              aria-label="Lọc theo chủ đề học vụ"
              value={filters.topic_slug || ''}
              onChange={(e) =>
                onChange({ ...filters, topic_slug: e.target.value || null })
              }
              className="h-9 px-3 rounded-[8px] text-xs font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor: filters.topic_slug
                  ? 'var(--brand-primary-soft)'
                  : 'var(--bg-surface-subtle)',
                color: filters.topic_slug ? 'var(--brand-primary)' : 'var(--text-primary)',
                border: `1px solid ${
                  filters.topic_slug ? 'var(--brand-primary-border)' : 'var(--border-default)'
                }`,
              }}
            >
              <option value="">Tất cả chủ đề</option>
              {TOPIC_OPTIONS.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>

            {/* Năm học */}
            <select
              aria-label="Lọc theo năm học"
              value={filters.academic_year || ''}
              onChange={(e) =>
                onChange({ ...filters, academic_year: e.target.value || null })
              }
              className="h-9 px-3 rounded-[8px] text-xs font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor: filters.academic_year
                  ? 'var(--brand-primary-soft)'
                  : 'var(--bg-surface-subtle)',
                color: filters.academic_year ? 'var(--brand-primary)' : 'var(--text-primary)',
                border: `1px solid ${
                  filters.academic_year ? 'var(--brand-primary-border)' : 'var(--border-default)'
                }`,
              }}
            >
              <option value="">Mọi năm học</option>
              {ACADEMIC_YEAR_OPTIONS.map((ay) => (
                <option key={ay} value={ay}>
                  Năm học {ay}
                </option>
              ))}
            </select>

            {/* Khóa / Hệ */}
            <select
              aria-label="Lọc theo khóa hoặc bậc đào tạo"
              value={filters.cohort || ''}
              onChange={(e) =>
                onChange({ ...filters, cohort: e.target.value || null })
              }
              className="h-9 px-3 rounded-[8px] text-xs font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor: filters.cohort
                  ? 'var(--brand-primary-soft)'
                  : 'var(--bg-surface-subtle)',
                color: filters.cohort ? 'var(--brand-primary)' : 'var(--text-primary)',
                border: `1px solid ${
                  filters.cohort ? 'var(--brand-primary-border)' : 'var(--border-default)'
                }`,
              }}
            >
              <option value="">Mọi khóa / bậc học</option>
              <optgroup label="Khóa Đại học">
                {COHORT_UNDERGRAD_OPTIONS.map((k) => (
                  <option key={k} value={k}>
                    Khóa {k}
                  </option>
                ))}
              </optgroup>
              <optgroup label="Bậc đào tạo">
                {COHORT_DEGREE_OPTIONS.map((deg) => (
                  <option key={deg.value} value={deg.value}>
                    {deg.label}
                  </option>
                ))}
              </optgroup>
            </select>

            {/* Quick Chip Từ 2024 */}
            <button
              type="button"
              onClick={toggleRecent2024}
              className="h-9 px-3 rounded-[8px] text-xs font-medium transition-colors"
              style={{
                backgroundColor:
                  filters.min_year === 2024
                    ? 'var(--brand-primary-soft)'
                    : 'var(--bg-surface-subtle)',
                color:
                  filters.min_year === 2024 ? 'var(--brand-primary)' : 'var(--text-secondary)',
                border: `1px solid ${
                  filters.min_year === 2024
                    ? 'var(--brand-primary-border)'
                    : 'var(--border-default)'
                }`,
              }}
            >
              Từ 2024 trở lại đây
            </button>

            {/* Năm văn bản cụ thể */}
            <select
              aria-label="Chọn năm văn bản cụ thể"
              value={filters.year !== null ? String(filters.year) : ''}
              onChange={(e) => handleYearSelectChange(e.target.value)}
              className="h-9 px-2.5 rounded-[8px] text-xs font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor:
                  filters.year !== null ? 'var(--brand-primary-soft)' : 'var(--bg-surface-subtle)',
                color: filters.year !== null ? 'var(--brand-primary)' : 'var(--text-secondary)',
                border: `1px solid ${
                  filters.year !== null ? 'var(--brand-primary-border)' : 'var(--border-default)'
                }`,
              }}
            >
              <option value="">Năm VB...</option>
              {DOCUMENT_YEAR_OPTIONS.map((y) => (
                <option key={y} value={String(y)}>
                  Năm {y}
                </option>
              ))}
            </select>

            {hasStudentCode && activeCount === 0 && (
              <button
                type="button"
                onClick={toggleRecent2024}
                className="inline-flex items-center gap-1 h-8 px-2.5 rounded-full text-[11.5px] font-medium transition-colors ml-auto"
                style={{
                  backgroundColor: 'var(--status-info-bg)',
                  color: 'var(--status-info-text)',
                  border: '1px solid var(--status-info-border)',
                }}
              >
                <Sparkles className="w-3 h-3" />
                <span>+ Lọc văn bản gần đây (từ 2024)</span>
              </button>
            )}
          </div>

          {/* Active Scope Summary Row on Desktop */}
          {activeCount > 0 && (
            <div className="hidden md:flex flex-wrap items-center gap-1.5 mt-2 pt-2 border-t border-[var(--border-subtle)] text-xs">
              <span style={{ color: 'var(--text-tertiary)' }}>Đang tra cứu trong:</span>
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
                    onClick={() => handleRemoveChip(chip.key)}
                    aria-label={`Bỏ lọc ${chip.label}`}
                    className="hover:opacity-75"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
              <button
                type="button"
                onClick={handleResetAll}
                className="inline-flex items-center gap-1 ml-1 font-medium hover:underline"
                style={{ color: 'var(--text-secondary)' }}
              >
                <RotateCcw className="w-3 h-3" />
                <span>Đặt lại tất cả</span>
              </button>
            </div>
          )}

          {/* Mobile Horizontal Strip (< 768px) */}
          <div className="flex md:hidden items-center gap-2 overflow-x-auto no-scrollbar py-0.5">
            <button
              type="button"
              onClick={() => setSheetOpen(true)}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded-[9px] text-xs font-semibold shrink-0"
              style={{
                backgroundColor:
                  activeCount > 0 ? 'var(--brand-primary-soft)' : 'var(--bg-surface-subtle)',
                color: activeCount > 0 ? 'var(--brand-primary)' : 'var(--text-primary)',
                border: `1px solid ${
                  activeCount > 0 ? 'var(--brand-primary-border)' : 'var(--border-default)'
                }`,
              }}
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>Bộ lọc học vụ{activeCount > 0 ? ` (${activeCount})` : ''}</span>
            </button>

            {activeCount === 0 ? (
              <button
                type="button"
                onClick={toggleRecent2024}
                className="inline-flex items-center gap-1 h-9 px-3 rounded-[9px] text-xs font-medium shrink-0"
                style={{
                  backgroundColor: 'var(--bg-surface-subtle)',
                  color: 'var(--text-secondary)',
                  border: '1px solid var(--border-default)',
                }}
              >
                <span>+ Từ 2024 trở lại đây</span>
              </button>
            ) : (
              <>
                {activeChips.map((chip) => (
                  <span
                    key={chip.key}
                    className="inline-flex items-center gap-1 h-8 px-2.5 rounded-full text-xs font-medium shrink-0"
                    style={{
                      backgroundColor: 'var(--brand-primary-soft)',
                      color: 'var(--brand-primary)',
                      border: '1px solid var(--brand-primary-border)',
                    }}
                  >
                    <span>{chip.label}</span>
                    <button
                      type="button"
                      onClick={() => handleRemoveChip(chip.key)}
                      aria-label={`Bỏ lọc ${chip.label}`}
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
                <button
                  type="button"
                  onClick={handleResetAll}
                  className="text-xs font-medium px-2 shrink-0 underline"
                  style={{ color: 'var(--text-secondary)' }}
                >
                  Xóa lọc
                </button>
              </>
            )}
          </div>
        </div>
      </section>

      {/* Mobile Bottom Sheet (< 768px) */}
      {isSheetOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Bộ lọc học vụ trên điện thoại"
          className="fixed inset-0 md:hidden flex flex-col justify-end"
          style={{
            zIndex: 'var(--z-modal)',
            backgroundColor: 'var(--bg-overlay)',
          }}
          onClick={() => setSheetOpen(false)}
        >
          <div
            className="w-full max-h-[78dvh] rounded-t-[18px] flex flex-col shadow-lg"
            style={{
              backgroundColor: 'var(--bg-surface-raised)',
              borderTop: '1px solid var(--border-default)',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              className="px-4 py-3.5 flex items-center justify-between"
              style={{ borderBottom: '1px solid var(--border-default)' }}
            >
              <div>
                <h3 className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
                  Bộ lọc văn bản học vụ
                </h3>
                <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  Khoanh vùng đúng khóa &amp; năm học áp dụng
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSheetOpen(false)}
                aria-label="Đóng bộ lọc"
                className="w-10 h-10 rounded-full flex items-center justify-center"
                style={{ color: 'var(--text-secondary)' }}
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 space-y-4 overflow-y-auto">
              <div>
                <label className="block text-sm font-medium mb-1.5">Chủ đề học vụ</label>
                <select
                  value={draftFilters.topic_slug || ''}
                  onChange={(e) =>
                    setDraftFilters((prev) => ({
                      ...prev,
                      topic_slug: e.target.value || null,
                    }))
                  }
                  className="w-full h-11 px-3 rounded-[10px] text-[16px]"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    border: '1px solid var(--border-strong)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <option value="">Tất cả chủ đề</option>
                  {TOPIC_OPTIONS.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1.5">Năm học áp dụng</label>
                <select
                  value={draftFilters.academic_year || ''}
                  onChange={(e) =>
                    setDraftFilters((prev) => ({
                      ...prev,
                      academic_year: e.target.value || null,
                    }))
                  }
                  className="w-full h-11 px-3 rounded-[10px] text-[16px]"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    border: '1px solid var(--border-strong)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <option value="">Mọi năm học</option>
                  {ACADEMIC_YEAR_OPTIONS.map((ay) => (
                    <option key={ay} value={ay}>
                      Năm học {ay}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1.5">Khóa / Bậc đào tạo</label>
                <select
                  value={draftFilters.cohort || ''}
                  onChange={(e) =>
                    setDraftFilters((prev) => ({
                      ...prev,
                      cohort: e.target.value || null,
                    }))
                  }
                  className="w-full h-11 px-3 rounded-[10px] text-[16px]"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    border: '1px solid var(--border-strong)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <option value="">Mọi khóa / bậc học</option>
                  <optgroup label="Khóa Đại học">
                    {COHORT_UNDERGRAD_OPTIONS.map((k) => (
                      <option key={k} value={k}>
                        Khóa {k}
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Bậc đào tạo">
                    {COHORT_DEGREE_OPTIONS.map((deg) => (
                      <option key={deg.value} value={deg.value}>
                        {deg.label}
                      </option>
                    ))}
                  </optgroup>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1.5">Độ mới văn bản</label>
                <select
                  value={
                    draftFilters.year !== null
                      ? String(draftFilters.year)
                      : draftFilters.min_year === 2024
                        ? 'min:2024'
                        : currentYearSelectValue && draftFilters === filters
                          ? currentYearSelectValue
                          : ''
                  }
                  onChange={(e) => {
                    const val = e.target.value;
                    if (!val) {
                      setDraftFilters((prev) => ({ ...prev, year: null, min_year: null }));
                    } else if (val === 'min:2024') {
                      setDraftFilters((prev) => ({ ...prev, min_year: 2024, year: null }));
                    } else {
                      setDraftFilters((prev) => ({
                        ...prev,
                        year: Number(val),
                        min_year: null,
                      }));
                    }
                  }}
                  className="w-full h-11 px-3 rounded-[10px] text-[16px]"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    border: '1px solid var(--border-strong)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <option value="">Mọi năm ban hành</option>
                  <option value="min:2024">Từ 2024 trở lại đây (Khuyến nghị)</option>
                  {DOCUMENT_YEAR_OPTIONS.map((y) => (
                    <option key={y} value={String(y)}>
                      Chỉ văn bản năm {y}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div
              className="p-4 flex items-center gap-3"
              style={{ borderTop: '1px solid var(--border-default)' }}
            >
              <button
                type="button"
                onClick={() => {
                  setDraftFilters({ ...EMPTY_FILTERS });
                  onChange({ ...EMPTY_FILTERS });
                  setSheetOpen(false);
                }}
                className="px-4 h-11 rounded-[10px] text-sm font-medium"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-strong)',
                  color: 'var(--text-primary)',
                }}
              >
                Đặt lại
              </button>
              <button
                type="button"
                onClick={() => {
                  onChange(draftFilters);
                  setSheetOpen(false);
                }}
                className="flex-1 h-11 rounded-[10px] text-sm font-semibold text-white"
                style={{ backgroundColor: 'var(--brand-primary)' }}
              >
                Áp dụng bộ lọc
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
