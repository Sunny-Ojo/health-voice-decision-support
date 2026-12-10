"use client";

import React from "react";

import type { Citation } from "@/types/clinical";

interface FormattedGuidanceProps {
  text: string;
  citations: Citation[];
  onSelectCitation: (citation: Citation) => void;
}

const INLINE_TOKEN_RE = /(\[[^\[\]]+?,\s*p\.\s*\d+\]|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;

function renderInline(
  line: string,
  citations: Citation[],
  onSelectCitation: (citation: Citation) => void,
): React.ReactNode[] {
  const parts = line.split(INLINE_TOKEN_RE);
  return parts.map((part, idx) => {
    if (!part) return null;

    if (part.startsWith("[") && part.endsWith("]")) {
      const matched = citations.find(
        (c) => c.label.toLowerCase() === part.toLowerCase(),
      );
      if (matched) {
        return (
          <button
            key={idx}
            type="button"
            onClick={() => onSelectCitation(matched)}
            className="mx-0.5 inline-flex items-center rounded bg-teal-100 px-1.5 py-0.5 text-xs font-semibold text-teal-900 hover:bg-teal-200"
          >
            {part}
          </button>
        );
      }
      return (
        <span
          key={idx}
          className="mx-0.5 inline-flex items-center rounded bg-slate-200 px-1.5 py-0.5 text-xs font-medium text-slate-700"
        >
          {part}
        </span>
      );
    }

    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-slate-950">
          {part.slice(2, -2)}
        </strong>
      );
    }

    if (part.startsWith("*") && part.endsWith("*")) {
      return (
        <em key={idx} className="italic text-slate-700">
          {part.slice(1, -1)}
        </em>
      );
    }

    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={idx}
          className="rounded bg-slate-200/80 px-1.5 py-0.5 font-mono text-xs text-slate-900"
        >
          {part.slice(1, -1)}
        </code>
      );
    }

    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export function stripMarkdownForSpeech(text: string): string {
  return text
    .replace(/\[[^\[\]]+?,\s*p\.\s*\d+\]/g, "")
    .replace(/[*_`#]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

export function FormattedGuidance({
  text,
  citations,
  onSelectCitation,
}: FormattedGuidanceProps) {
  const lines = text.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let listItems: { indent: number; content: string }[] = [];

  const flushList = (keyPrefix: number) => {
    if (listItems.length === 0) return;
    blocks.push(
      <ul key={`list-${keyPrefix}`} className="space-y-2 pl-1">
        {listItems.map((item, idx) => (
          <li
            key={idx}
            className={`flex items-start gap-2 ${item.indent > 0 ? "ml-5" : ""}`}
          >
            <span
              aria-hidden="true"
              className={`mt-2 h-1.5 w-1.5 shrink-0 rounded-full ${
                item.indent > 0 ? "bg-slate-400" : "bg-teal-700"
              }`}
            />
            <span className="leading-relaxed">
              {renderInline(item.content, citations, onSelectCitation)}
            </span>
          </li>
        ))}
      </ul>,
    );
    listItems = [];
  };

  lines.forEach((rawLine, index) => {
    const bulletMatch = rawLine.match(/^(\s*)[*-]\s+(.*)$/);
    if (bulletMatch) {
      listItems.push({
        indent: bulletMatch[1].length,
        content: bulletMatch[2],
      });
      return;
    }

    flushList(index);
    const trimmed = rawLine.trim();
    if (!trimmed) return;

    if (trimmed.startsWith("### ")) {
      blocks.push(
        <h3 key={`h-${index}`} className="pt-1 text-sm font-bold text-slate-950">
          {renderInline(trimmed.slice(4), citations, onSelectCitation)}
        </h3>,
      );
    } else {
      blocks.push(
        <p key={`p-${index}`} className="leading-relaxed">
          {renderInline(trimmed, citations, onSelectCitation)}
        </p>,
      );
    }
  });

  flushList(lines.length);

  return <div className="space-y-3 text-sm text-slate-900">{blocks}</div>;
}
