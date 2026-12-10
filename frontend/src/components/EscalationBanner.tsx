"use client";

import type { SafetyAssessment } from "@/types/clinical";

interface EscalationBannerProps {
  safety: SafetyAssessment;
}

export function EscalationBanner({ safety }: EscalationBannerProps) {
  if (!safety.requires_escalation || safety.level === "none") {
    return null;
  }

  const isEmergency = safety.level === "emergency";

  return (
    <section
      role="alert"
      aria-live="assertive"
      className={`overflow-hidden rounded-2xl border shadow-sm ${
        isEmergency
          ? "border-red-300 bg-red-50/95 text-red-950"
          : "border-amber-300 bg-amber-50/95 text-amber-950"
      }`}
    >
      <div className="flex">
        <div
          aria-hidden="true"
          className={`w-1.5 shrink-0 ${isEmergency ? "bg-red-600" : "bg-amber-500"}`}
        />
        <div className="flex-1 p-4 sm:p-5">
          <div className="flex items-start gap-3">
            <div
              className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                isEmergency ? "bg-red-600 text-white" : "bg-amber-500 text-white"
              }`}
            >
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2.2}
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
            </div>

            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider ${
                    isEmergency ? "bg-red-600 text-white" : "bg-amber-600 text-white"
                  }`}
                >
                  {isEmergency ? "Emergency Red Flag" : "Clinician Review Required"}
                </span>
              </div>

              <h2 className="mt-1.5 text-sm font-bold tracking-tight sm:text-base">
                {safety.banner_title ?? "Escalate to Clinician"}
              </h2>

              {safety.banner_message && (
                <p className="mt-1 text-sm leading-relaxed opacity-90">
                  {safety.banner_message}
                </p>
              )}

              {safety.matched_triggers.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {safety.matched_triggers.map((trigger) => (
                    <span
                      key={trigger}
                      className={`inline-flex items-center rounded-lg px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${
                        isEmergency
                          ? "bg-white/90 text-red-900 ring-red-200"
                          : "bg-white/90 text-amber-900 ring-amber-200"
                      }`}
                    >
                      {trigger}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
