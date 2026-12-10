"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { isSpeechRecognitionSupported, startBrowserListening } from "@/lib/speech";

interface VoiceCapturePanelProps {
  onConfirmQuestion: (confirmedQuestion: string) => void;
  isSubmitting: boolean;
}

const QUICK_PROMPTS = [
  "What is the ORS dosage for a child with some dehydration?",
  "Child has convulsions and is unable to drink",
  "When should I reassess a child on Treatment Plan B?",
];

export function VoiceCapturePanel({
  onConfirmQuestion,
  isSubmitting,
}: VoiceCapturePanelProps) {
  const [draftTranscript, setDraftTranscript] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [needsConfirmation, setNeedsConfirmation] = useState(false);
  const speechSupported = useSyncExternalStore(
    () => () => undefined,
    isSpeechRecognitionSupported,
    () => false,
  );
  const stopRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      stopRef.current?.();
    };
  }, []);

  const handleToggleListening = () => {
    if (isListening) {
      stopRef.current?.();
      setIsListening(false);
      return;
    }

    setVoiceError(null);
    setIsListening(true);
    stopRef.current = startBrowserListening({
      onTranscript: (text, isFinal) => {
        setDraftTranscript(text);
        if (isFinal && text.length > 0) {
          setNeedsConfirmation(true);
        }
      },
      onError: (msg) => {
        setVoiceError(msg);
        setIsListening(false);
      },
      onEnd: () => {
        setIsListening(false);
        setNeedsConfirmation(true);
      },
    });
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const cleaned = draftTranscript.trim();
    if (!cleaned || isSubmitting) return;
    setNeedsConfirmation(false);
    onConfirmQuestion(cleaned);
  };

  const statusLabel = isSubmitting
    ? "Checking approved guidelines..."
    : isListening
      ? "Listening continuously — tap Stop when finished"
      : needsConfirmation && draftTranscript.trim()
        ? "Transcript ready — verify before querying"
        : "Tap the microphone to ask a clinical question";

  return (
    <form
      onSubmit={handleSubmit}
      className="overflow-hidden rounded-3xl border border-slate-200/90 bg-white shadow-sm"
    >
      {/* Voice Assistant Centrepiece */}
      <div className="border-b border-slate-100 bg-gradient-to-b from-teal-50/70 via-white to-white px-5 py-6 sm:px-7">
        <div className="flex flex-col items-center text-center">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-semibold tracking-wide ${isListening
              ? "bg-red-100 text-red-800"
              : isSubmitting
                ? "bg-teal-100 text-teal-900"
                : "bg-slate-100 text-slate-700"
              }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${isListening
                ? "animate-pulse bg-red-600"
                : isSubmitting
                  ? "animate-pulse bg-teal-600"
                  : "bg-emerald-500"
                }`}
            />
            {isListening
              ? "Live Voice Capture"
              : isSubmitting
                ? "Analyzing Guidelines"
                : "Voice Clinical Assistant"}
          </span>

          {/* Tactile Microphone Button */}
          <div className="relative mt-5 flex items-center justify-center">
            {isListening && (
              <span
                aria-hidden="true"
                className="absolute h-24 w-24 animate-ping rounded-full bg-red-400/25"
              />
            )}
            <button
              type="button"
              onClick={handleToggleListening}
              disabled={!speechSupported || isSubmitting}
              aria-label={isListening ? "Stop voice recording" : "Start voice recording"}
              className={`relative flex h-20 w-20 items-center justify-center rounded-full shadow-lg transition-all duration-200 focus:outline-none focus:ring-4 ${isListening
                ? "scale-105 bg-red-600 text-white cursor-pointer shadow-red-600/25 hover:bg-red-700 focus:ring-red-500/30"
                : "bg-teal-700 text-white shadow-teal-700/25 cursor-pointer hover:scale-105 hover:bg-teal-800 focus:ring-teal-600/30 disabled:scale-100 disabled:bg-slate-300 disabled:text-slate-500 disabled:shadow-none"
                }`}
            >
              {isListening ? (
                <svg
                  className="h-7 w-7"
                  viewBox="0 0 24 24"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <rect x="6" y="6" width="12" height="12" rx="2.5" />
                </svg>
              ) : (
                <svg
                  className="h-8 w-8"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                  <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                  <line x1="12" y1="19" x2="12" y2="22" />
                </svg>
              )}
            </button>
          </div>

          {/* Animated Waveform while Listening */}
          {isListening ? (
            <div
              aria-hidden="true"
              className="mt-4 flex h-5 items-center justify-center gap-1"
            >
              {[0, 150, 300, 100, 250, 50, 200].map((delay, idx) => (
                <span
                  key={idx}
                  style={{ animationDelay: `${delay}ms` }}
                  className="animate-voice-wave h-5 w-1 rounded-full bg-red-500"
                />
              ))}
            </div>
          ) : (
            <p className="mt-4 text-sm font-medium text-slate-700">{statusLabel}</p>
          )}

          {!speechSupported && (
            <p className="mt-2 rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
              Web Speech API is unavailable in this browser — type your question below.
            </p>
          )}
          {voiceError && (
            <p className="mt-2 rounded-lg bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700">
              {voiceError}
            </p>
          )}
        </div>
      </div>

      {/* Step 2: Transcript Confirmation & Edit Area */}
      <div className="p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="transcript-input"
            className="text-xs font-semibold uppercase tracking-wider text-slate-600"
          >
            Transcript Confirmation
          </label>
          <span className="text-[11px] text-slate-500">
            Verify or edit noisy-clinic speech before querying
          </span>
        </div>

        <textarea
          id="transcript-input"
          rows={3}
          value={draftTranscript}
          onChange={(e) => setDraftTranscript(e.target.value)}
          placeholder="Speak above or type your clinical question (e.g., ORS dosage for some dehydration)..."
          className={`mt-2 w-full resize-none rounded-2xl border p-3.5 text-sm leading-relaxed text-slate-900 transition focus:bg-white focus:outline-none focus:ring-4 ${needsConfirmation && draftTranscript.trim()
            ? "border-teal-400 bg-teal-50/30 focus:border-teal-600 focus:ring-teal-600/15"
            : "border-slate-200 bg-slate-50/80 focus:border-teal-600 focus:ring-teal-600/15"
            }`}
        />

        {needsConfirmation && draftTranscript.trim().length > 0 && (
          <div className="mt-2.5 flex items-center gap-2 rounded-xl bg-teal-50 px-3.5 py-2 text-xs font-medium text-teal-900">
            <svg
              className="h-4 w-4 shrink-0 text-teal-700"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2.2}
              aria-hidden="true"
            >
              <path d="M20 6 9 17l-5-5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>
              Transcript captured. Confirm accuracy below before requesting clinical guidance.
            </span>
          </div>
        )}

        {/* Quick-fill sample clinical prompts when empty */}
        {draftTranscript.length === 0 && !isListening && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => {
                  setDraftTranscript(sample);
                  setNeedsConfirmation(true);
                }}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-medium text-slate-600 transition hover:border-teal-300 hover:bg-teal-50 hover:text-teal-900"
              >
                {sample}
              </button>
            ))}
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => {
              setDraftTranscript("");
              setNeedsConfirmation(false);
              setVoiceError(null);
            }}
            disabled={draftTranscript.length === 0 || isSubmitting}
            className="rounded-xl px-3 py-2 text-xs font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 disabled:invisible"
          >
            Clear transcript
          </button>

          <button
            type="submit"
            disabled={!draftTranscript.trim() || isSubmitting || isListening}
            className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none"
          >
            {isSubmitting ? (
              <>
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
                <span>Checking Guidelines...</span>
              </>
            ) : (
              <span>Confirm &amp; Ask Guidelines</span>
            )}
          </button>
        </div>
      </div>
    </form>
  );
}
