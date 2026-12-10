"use client";

import { useState } from "react";

import { synthesizeServerAudio } from "@/lib/api";
import { speakWithBrowser, stopBrowserSpeech } from "@/lib/speech";
import type { Citation, DecisionSupportResponse } from "@/types/clinical";

import { EscalationBanner } from "./EscalationBanner";
import { FormattedGuidance, stripMarkdownForSpeech } from "./FormattedGuidance";

interface GuidanceCardProps {
  result: DecisionSupportResponse;
  ttsClientSide: boolean;
  isFromOfflineCache?: boolean;
}

export function GuidanceCard({
  result,
  ttsClientSide,
  isFromOfflineCache = false,
}: GuidanceCardProps) {
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(
    result.citations[0] ?? null,
  );
  const [isSpeaking, setIsSpeaking] = useState(false);

  const handleReadAloud = async () => {
    if (isSpeaking) {
      stopBrowserSpeech();
      setIsSpeaking(false);
      return;
    }

    const cleanAnswer = stripMarkdownForSpeech(result.answer);
    const spokenText = result.safety.requires_escalation
      ? `${result.safety.banner_title ?? "Escalate to clinician"}. ${cleanAnswer}`
      : cleanAnswer;

    if (ttsClientSide || isFromOfflineCache) {
      setIsSpeaking(true);
      const started = speakWithBrowser(spokenText, () => setIsSpeaking(false));
      if (!started) setIsSpeaking(false);
      return;
    }

    try {
      setIsSpeaking(true);
      const blob = await synthesizeServerAudio(spokenText);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => {
        URL.revokeObjectURL(url);
        setIsSpeaking(false);
      };
      await audio.play();
    } catch {
      const started = speakWithBrowser(spokenText, () => setIsSpeaking(false));
      if (!started) setIsSpeaking(false);
    }
  };

  return (
    <article className="space-y-4 rounded-3xl border border-slate-200/90 bg-white p-5 shadow-sm sm:p-6">
      <EscalationBanner safety={result.safety} />

      {result.transcript_warning && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs leading-relaxed text-amber-950">
          <span className="mt-0.5 font-bold">Note:</span>
          <span>{result.transcript_warning}</span>
        </div>
      )}

      {/* Header Row: Grounding Status + Read Aloud */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
              result.grounded
                ? "bg-emerald-50 text-emerald-900 ring-1 ring-inset ring-emerald-200"
                : "bg-slate-100 text-slate-800 ring-1 ring-inset ring-slate-200"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                result.grounded ? "bg-emerald-600" : "bg-slate-500"
              }`}
            />
            {result.grounded ? "Guideline-Grounded Guidance" : "Not Covered — Refused Safely"}
          </span>

          {isFromOfflineCache && (
            <span className="inline-flex items-center rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-800 ring-1 ring-inset ring-indigo-200">
              Offline Cache
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={handleReadAloud}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
            isSpeaking
              ? "border-teal-600 bg-teal-50 text-teal-900"
              : "border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50"
          }`}
        >
          <svg
            className="h-3.5 w-3.5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
            <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
            <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
          </svg>
          <span>{isSpeaking ? "Stop Speaking" : "Read Aloud"}</span>
        </button>
      </div>

      {/* Confirmed Question */}
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Confirmed Clinical Question
        </p>
        <p className="mt-1 text-base font-semibold tracking-tight text-slate-950">
          {result.question}
        </p>
      </div>

      {/* Structured Clinical Guidance */}
      <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-4 sm:p-5">
        <FormattedGuidance
          text={result.answer}
          citations={result.citations}
          onSelectCitation={setSelectedCitation}
        />
      </div>

      {/* Supporting Guideline Sources */}
      {result.citations.length > 0 && (
        <div className="space-y-3 pt-1">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Supporting Guideline Sources ({result.citations.length})
            </p>
            <span className="text-[11px] text-slate-400">Click any citation to inspect</span>
          </div>

          <div className="flex flex-wrap gap-2">
            {result.citations.map((citation) => {
              const active = selectedCitation?.chunk_id === citation.chunk_id;
              return (
                <button
                  key={citation.chunk_id}
                  type="button"
                  onClick={() => setSelectedCitation(citation)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "bg-teal-700 text-white shadow-sm"
                      : "bg-teal-50 text-teal-900 ring-1 ring-inset ring-teal-200/80 hover:bg-teal-100"
                  }`}
                >
                  {citation.label}
                </button>
              );
            })}
          </div>

          {selectedCitation && (
            <div className="rounded-2xl border border-teal-200/80 bg-teal-50/40 p-4 text-xs text-slate-800">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-teal-100 pb-2">
                <span className="font-bold text-teal-950">
                  {selectedCitation.guideline_title} · Page {selectedCitation.page_number}
                </span>
                <span className="rounded-md bg-white/80 px-2 py-0.5 font-medium text-teal-800 ring-1 ring-inset ring-teal-200/70">
                  {selectedCitation.section}
                </span>
              </div>
              <p className="mt-2.5 leading-relaxed text-slate-700">
                &ldquo;{selectedCitation.excerpt}&rdquo;
              </p>
            </div>
          )}
        </div>
      )}
    </article>
  );
}
