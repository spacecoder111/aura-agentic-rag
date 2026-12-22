import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Source } from "../lib/types";

interface MarkdownRendererProps {
  content: string;
  sources?: Source[];
  onCitationClick?: (citationId: string) => void;
  streaming?: boolean;
}

const CITATION_REGEX = /(\[S\d+(?:,\s*p\.\d+)?\])/g;

function renderWithCitations(
  node: React.ReactNode,
  sources: Source[] | undefined,
  onCitationClick: ((cid: string) => void) | undefined
): React.ReactNode {
  if (typeof node === "string") {
    const parts = node.split(CITATION_REGEX);
    if (parts.length === 1) return node;
    return parts.map((part, i) => {
      const m = part.match(/^\[(S(\d+))(?:,\s*p\.(\d+))?\]$/);
      if (!m) return <React.Fragment key={i}>{part}</React.Fragment>;
      const cid = m[1];
      const num = m[2];
      const page = m[3];
      const src = sources?.find((s) => s.citation_id === cid);
      return (
        <button
          key={i}
          type="button"
          onClick={() => onCitationClick?.(cid)}
          title={src ? `${src.filename}${src.page ? `, p.${src.page}` : ""}` : cid}
          className="citation-chip"
        >
          {num}
          {page && page !== "1" ? `:${page}` : ""}
        </button>
      );
    });
  }
  if (Array.isArray(node)) {
    return node.map((child, i) => (
      <React.Fragment key={i}>{renderWithCitations(child, sources, onCitationClick)}</React.Fragment>
    ));
  }
  return node;
}

export function MarkdownRenderer({ content, sources, onCitationClick, streaming }: MarkdownRendererProps) {
  return (
    <div className={`aura-prose ${streaming ? "streaming-caret" : ""}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p>{renderWithCitations(children, sources, onCitationClick)}</p>,
          li: ({ children }) => <li>{renderWithCitations(children, sources, onCitationClick)}</li>,
          blockquote: ({ children }) => (
            <blockquote>{renderWithCitations(children, sources, onCitationClick)}</blockquote>
          ),
          td: ({ children }) => <td>{renderWithCitations(children, sources, onCitationClick)}</td>,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
