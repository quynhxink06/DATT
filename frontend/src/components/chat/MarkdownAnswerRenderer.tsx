import React, { useMemo } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface MarkdownAnswerRendererProps {
  content: string;
  availableCitationIndices?: Set<number>;
  onCitationClick?: (citationIndex: number) => void;
}

function injectCitationAnchors(text: string, validIndices?: Set<number>): string {
  if (!validIndices || validIndices.size === 0) return text;
  // Tách khối code ```...``` để không thay thế nhầm bên trong code block
  const parts = text.split(/(```[\s\S]*?```|`[^`\n]+`)/g);
  return parts
    .map((part, idx) => {
      if (idx % 2 === 1) return part;
      return part.replace(/\[(\d{1,2})\](?!\(|:)/g, (full, numStr) => {
        const num = Number(numStr);
        if (validIndices.has(num)) {
          return `[${numStr}](#tlu-cite-${num})`;
        }
        return full;
      });
    })
    .join('');
}

export const MarkdownAnswerRenderer: React.FC<MarkdownAnswerRendererProps> = ({
  content,
  availableCitationIndices,
  onCitationClick,
}) => {
  const processedContent = useMemo(
    () => injectCitationAnchors(content, availableCitationIndices),
    [content, availableCitationIndices]
  );

  return (
    <div className="tlu-prose break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          table: ({ children }) => (
            <div className="overflow-x-auto -mx-1 px-1 my-3">
              <table>{children}</table>
            </div>
          ),
          a: ({ href, children }) => {
            if (href && href.startsWith('#tlu-cite-')) {
              const idx = Number(href.replace('#tlu-cite-', ''));
              return (
                <button
                  type="button"
                  onClick={() => onCitationClick?.(idx)}
                  aria-label={`Xem nguồn trích dẫn số ${idx}`}
                  className="inline-flex items-center justify-center min-w-[20px] h-[19px] px-1 mx-0.5 rounded text-[11px] font-bold align-baseline transition-transform hover:scale-105 tlu-tabular-nums"
                  style={{
                    backgroundColor: 'var(--brand-primary-soft)',
                    color: 'var(--brand-primary)',
                    border: '1px solid var(--brand-primary-border)',
                  }}
                >
                  [{children}]
                </button>
              );
            }
            return (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            );
          },
        }}
      >
        {processedContent}
      </ReactMarkdown>
    </div>
  );
};
