import React, { useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  MapPin,
} from 'lucide-react';
import { Citation } from '../../types/api';

export interface CitationCardProps {
  citation: Citation;
  fallbackIndex: number;
  messageId: string;
  compact?: boolean;
}

export const CitationCard: React.FC<CitationCardProps> = ({
  citation,
  fallbackIndex,
  messageId,
  compact = false,
}) => {
  const [expanded, setExpanded] = useState<boolean>(false);

  const displayIndex = citation.index ?? fallbackIndex;

  // Quy tắc fallback bắt buộc từ DESIGN_SPEC 4.2.B
  const rawHeadingRoot = citation.heading_path
    ? citation.heading_path.split('>')[0]?.trim()
    : '';
  const displayTitle =
    (citation.title && citation.title.trim()) ||
    rawHeadingRoot ||
    (citation.doc_id ? `Văn bản học vụ (${citation.doc_id})` : 'Văn bản học vụ ĐH Thăng Long');

  const showHeadingPath =
    Boolean(citation.heading_path && citation.heading_path.trim()) &&
    citation.heading_path?.trim() !== displayTitle.trim();

  const numericYear =
    citation.year !== null && citation.year !== undefined && citation.year !== ''
      ? Number(citation.year)
      : null;
  const hasValidYear = numericYear !== null && !Number.isNaN(numericYear) && numericYear > 1900;
  const isLegacyDoc = hasValidYear && numericYear <= 2022;

  const rawScore = typeof citation.score === 'number' ? citation.score : null;

  const targetUrl = citation.target_url?.trim() || '';
  const sourcePageUrl = citation.source_page_url?.trim() || '';
  const hasDistinctSourcePage = Boolean(sourcePageUrl && sourcePageUrl !== targetUrl);

  const snippetText = citation.snippet?.trim() || '';
  const canExpandSnippet = snippetText.length > 130;

  return (
    <article
      id={`citation-${messageId}-${displayIndex}`}
      className="rounded-[12px] p-3.5 flex flex-col justify-between transition-all"
      style={{
        backgroundColor: 'var(--citation-bg)',
        border: '1px solid var(--citation-border)',
      }}
    >
      <div>
        {/* Header: Index + Title + Score */}
        <div className="flex items-start justify-between gap-2.5">
          <div className="flex items-start gap-2.5 min-w-0">
            <span
              className="w-[22px] h-[22px] rounded-[6px] text-xs font-bold flex items-center justify-center shrink-0 mt-0.5 tlu-tabular-nums"
              style={{
                backgroundColor: 'var(--citation-index-bg)',
                color: 'var(--citation-index-text)',
              }}
            >
              {displayIndex}
            </span>
            <h4
              className="text-sm font-semibold leading-snug line-clamp-2"
              style={{ color: 'var(--text-primary)' }}
              title={displayTitle}
            >
              {displayTitle}
            </h4>
          </div>

          {rawScore !== null && rawScore > 0 && (
            <div className="shrink-0">
              {rawScore <= 0.1 ? (
                <span
                  title={`Điểm RRF: ${rawScore.toFixed(4)}`}
                  className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium tlu-tabular-nums"
                  style={{
                    backgroundColor: 'var(--bg-surface-subtle)',
                    color: 'var(--text-secondary)',
                    border: '1px solid var(--border-default)',
                  }}
                >
                  Hạng #{fallbackIndex}
                </span>
              ) : (
                <span
                  title={`Độ tương đồng: ${rawScore.toFixed(3)}`}
                  className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold tlu-tabular-nums"
                  style={
                    rawScore >= 0.75
                      ? {
                          backgroundColor: 'var(--status-success-bg)',
                          color: 'var(--status-success-text)',
                          border: '1px solid var(--status-success-border)',
                        }
                      : {
                          backgroundColor: 'var(--bg-surface-subtle)',
                          color: 'var(--text-secondary)',
                          border: '1px solid var(--border-default)',
                        }
                  }
                >
                  {Math.round(Math.min(rawScore, 1) * 100)}%
                </span>
              )}
            </div>
          )}
        </div>

        {/* Heading Path */}
        {showHeadingPath && (
          <p
            className="mt-1.5 flex items-start gap-1.5 text-[12.5px] leading-snug"
            style={{ color: 'var(--text-secondary)' }}
          >
            <MapPin className="w-3.5 h-3.5 mt-0.5 shrink-0" style={{ color: 'var(--text-link)' }} />
            <span className="line-clamp-2">{citation.heading_path}</span>
          </p>
        )}

        {/* Academic Year / Document Year / Legacy Warning Badges */}
        {(citation.academic_year || hasValidYear || (citation.cohorts && citation.cohorts.length > 0)) && (
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            {citation.academic_year && (
              <span
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11.5px] font-medium tlu-tabular-nums"
                style={{
                  backgroundColor: 'var(--status-info-bg)',
                  color: 'var(--status-info-text)',
                  border: '1px solid var(--status-info-border)',
                }}
              >
                <Calendar className="w-3 h-3" />
                <span>Năm học: {citation.academic_year}</span>
              </span>
            )}

            {hasValidYear && !isLegacyDoc && (
              <span
                className="inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-medium tlu-tabular-nums"
                style={{
                  backgroundColor: 'var(--bg-surface-subtle)',
                  color: 'var(--text-secondary)',
                  border: '1px solid var(--border-default)',
                }}
              >
                Năm VB: {numericYear}
              </span>
            )}

            {isLegacyDoc && (
              <span
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11.5px] font-medium"
                style={{
                  backgroundColor: 'var(--status-warning-bg)',
                  color: 'var(--status-warning-text)',
                  border: '1px solid var(--status-warning-border)',
                }}
              >
                <AlertTriangle className="w-3 h-3 shrink-0" />
                <span>Văn bản năm {numericYear} — lưu ý kiểm tra hiệu lực</span>
              </span>
            )}

            {citation.cohorts && citation.cohorts.length > 0 && (
              <span
                className="inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-mono"
                style={{
                  backgroundColor: 'var(--bg-surface-subtle)',
                  color: 'var(--text-secondary)',
                  border: '1px solid var(--border-default)',
                }}
              >
                {citation.cohorts.slice(0, 3).join(', ')}
              </span>
            )}
          </div>
        )}

        {/* Snippet Quote */}
        {snippetText && (
          <div
            className="mt-2.5 px-3 py-2 rounded-r-[8px] text-[13px] leading-relaxed"
            style={{
              backgroundColor: 'var(--bg-surface-subtle)',
              borderLeft: '2px solid var(--border-strong)',
              color: 'var(--text-secondary)',
            }}
          >
            <p className={expanded ? '' : 'line-clamp-2'}>“{snippetText}”</p>
            {canExpandSnippet && (
              <button
                type="button"
                onClick={() => setExpanded((prev) => !prev)}
                className="mt-1 inline-flex items-center gap-1 text-xs font-medium hover:underline"
                style={{ color: 'var(--text-link)' }}
              >
                {expanded ? (
                  <>
                    <span>Thu gọn</span>
                    <ChevronUp className="w-3.5 h-3.5" />
                  </>
                ) : (
                  <>
                    <span>Xem thêm đoạn trích</span>
                    <ChevronDown className="w-3.5 h-3.5" />
                  </>
                )}
              </button>
            )}
          </div>
        )}
      </div>

      {/* Footer Action Links */}
      {(targetUrl || sourcePageUrl) && (
        <div
          className={`mt-3 pt-2.5 flex flex-wrap items-center gap-2 ${
            compact ? 'text-xs' : 'text-xs'
          }`}
          style={{ borderTop: '1px solid var(--border-subtle)' }}
        >
          {targetUrl && (
            <a
              href={targetUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-2.5 min-h-[36px] rounded-[8px] font-semibold transition-colors"
              style={{
                backgroundColor: 'var(--status-info-bg)',
                color: 'var(--status-info-text)',
                border: '1px solid var(--status-info-border)',
              }}
            >
              <FileText className="w-3.5 h-3.5 shrink-0" />
              <span>Mở tệp gốc</span>
              <ExternalLink className="w-3 h-3 opacity-80 shrink-0" />
            </a>
          )}

          {(hasDistinctSourcePage || (!targetUrl && sourcePageUrl)) && (
            <a
              href={sourcePageUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-2.5 min-h-[36px] rounded-[8px] font-medium transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface)',
                color: 'var(--text-link)',
                border: '1px solid var(--border-default)',
              }}
            >
              <span>Bài đăng gốc</span>
              <ExternalLink className="w-3 h-3 opacity-80 shrink-0" />
            </a>
          )}
        </div>
      )}
    </article>
  );
};
