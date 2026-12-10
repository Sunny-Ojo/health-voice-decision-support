"use client";

import { useMemo, useState, useSyncExternalStore } from "react";

import {
  useGuidanceQueryMutation,
  useGuidelinesQuery,
  useHealthQuery,
} from "@/hooks/useClinicalQueries";
import {
  clearAuthSession,
  getAuthSessionRaw,
  subscribeAuthSession,
} from "@/lib/auth";
import {
  findOfflineMatch,
  getCachedGuidanceRaw,
  saveCachedGuidance,
  subscribeCachedGuidance,
} from "@/lib/offlineCache";
import type {
  AuthSession,
  CachedGuidanceEntry,
  DecisionSupportResponse,
} from "@/types/clinical";

import { GuidanceCard } from "./GuidanceCard";
import { GuidelineUploadDrawer } from "./GuidelineUploadDrawer";
import { LoginScreen } from "./LoginScreen";
import { RecentGuidancePanel } from "./RecentGuidancePanel";
import { VoiceCapturePanel } from "./VoiceCapturePanel";

function subscribeOnlineStatus(callback: () => void): () => void {
  window.addEventListener("online", callback);
  window.addEventListener("offline", callback);
  return () => {
    window.removeEventListener("online", callback);
    window.removeEventListener("offline", callback);
  };
}

function GuidanceSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Searching approved clinical guidelines"
      className="space-y-4 rounded-3xl border border-slate-200/90 bg-white p-6 shadow-sm"
    >
      <div className="flex items-center gap-3">
        <div className="h-6 w-44 animate-pulse rounded-full bg-teal-100" />
        <div className="ml-auto h-8 w-24 animate-pulse rounded-xl bg-slate-100" />
      </div>
      <div className="space-y-2.5 pt-2">
        <div className="h-4 w-3/4 animate-pulse rounded-lg bg-slate-200/80" />
        <div className="h-4 w-full animate-pulse rounded-lg bg-slate-100" />
        <div className="h-4 w-5/6 animate-pulse rounded-lg bg-slate-100" />
        <div className="h-4 w-2/3 animate-pulse rounded-lg bg-slate-100" />
      </div>
      <div className="flex gap-2 pt-2">
        <div className="h-7 w-32 animate-pulse rounded-xl bg-teal-50" />
        <div className="h-7 w-28 animate-pulse rounded-xl bg-teal-50" />
      </div>
    </div>
  );
}

export function ClinicalWorkspace() {
  const authRaw = useSyncExternalStore(
    subscribeAuthSession,
    getAuthSessionRaw,
    () => "",
  );
  const session = useMemo<AuthSession | null>(() => {
    if (!authRaw) return null;
    try {
      return JSON.parse(authRaw) as AuthSession;
    } catch {
      return null;
    }
  }, [authRaw]);

  const isOnline = useSyncExternalStore(
    subscribeOnlineStatus,
    () => navigator.onLine,
    () => true,
  );
  const cachedRaw = useSyncExternalStore(
    subscribeCachedGuidance,
    getCachedGuidanceRaw,
    () => "[]",
  );
  const recentCache = useMemo<CachedGuidanceEntry[]>(() => {
    try {
      const parsed = JSON.parse(cachedRaw) as CachedGuidanceEntry[];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }, [cachedRaw]);

  const [activeResult, setActiveResult] = useState<DecisionSupportResponse | null>(null);
  const [isOfflineResult, setIsOfflineResult] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const healthQuery = useHealthQuery();
  const guidelinesQuery = useGuidelinesQuery();
  const guidanceMutation = useGuidanceQueryMutation();

  if (!session) {
    return <LoginScreen />;
  }

  const health = healthQuery.data?.data ?? null;
  const guidelines = guidelinesQuery.data?.data ?? [];
  const { user } = session;

  const handleConfirmQuestion = async (confirmedQuestion: string) => {
    setStatusMessage(null);

    try {
      const envelope = await guidanceMutation.mutateAsync(confirmedQuestion);
      if (envelope.data) {
        setActiveResult(envelope.data);
        setIsOfflineResult(false);
        saveCachedGuidance(envelope.data);
      }
    } catch (err) {
      const cachedMatch = findOfflineMatch(confirmedQuestion);
      if (cachedMatch) {
        setActiveResult(cachedMatch.response);
        setIsOfflineResult(true);
        setStatusMessage(
          "Clinic connection or provider unavailable — showing matching locally cached guidance.",
        );
      } else {
        setStatusMessage(
          err instanceof Error
            ? `${err.message}. No matching offline cached guidance found; escalate urgent cases to a clinician.`
            : "Unable to reach decision-support server. Escalate urgent cases to a clinician.",
        );
      }
    }
  };

  return (
    <div className="min-h-screen bg-slate-50/90">
      {/* Top Clinical Navigation Bar */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-teal-700 text-white shadow-sm">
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
                <path d="M12 5v14" />
                <path d="M5 12h14" />
              </svg>
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-950 sm:text-lg">
                HealthVoice Clinical Support
              </h1>
              <p className="text-[11px] font-medium text-slate-500">
                Approved guidelines only · Cited · Red-flag escalation
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-semibold ${
                isOnline
                  ? "bg-emerald-50 text-emerald-900 ring-1 ring-inset ring-emerald-200"
                  : "bg-amber-50 text-amber-900 ring-1 ring-inset ring-amber-200"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  isOnline ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              {isOnline ? "Connected" : "Offline"}
            </span>

            <div className="hidden items-center gap-2 rounded-full border border-slate-200 bg-slate-50 py-1 pl-3 pr-2 sm:flex">
              <span className="font-semibold text-slate-800">{user.full_name}</span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                  user.role === "clinical_admin"
                    ? "bg-teal-700 text-white"
                    : "bg-slate-200 text-slate-700"
                }`}
              >
                {user.role === "clinical_admin" ? "Admin" : "Staff"}
              </span>
            </div>

            <button
              type="button"
              onClick={() => {
                setActiveResult(null);
                clearAuthSession();
              }}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
            >
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
        {/* Compact Clinical Activity Strip */}
        <section
          aria-label="Clinical system overview"
          className="grid grid-cols-1 gap-3 sm:grid-cols-3"
        >
          <div className="rounded-2xl border border-slate-200/80 bg-white px-4 py-3.5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Approved Guidelines
            </p>
            <p className="mt-1 text-xl font-bold text-slate-950">
              {guidelines.length}{" "}
              <span className="text-xs font-medium text-slate-500">indexed PDFs</span>
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-white px-4 py-3.5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Offline Guidance Cache
            </p>
            <p className="mt-1 text-xl font-bold text-slate-950">
              {recentCache.length}{" "}
              <span className="text-xs font-medium text-slate-500">saved answers</span>
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-white px-4 py-3.5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Clinical Safety Layer
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-sm font-bold text-emerald-800">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Red-Flag Escalation Active
            </p>
          </div>
        </section>

        {/* Main Responsive Two-Column Clinical Workspace */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Primary Column: Voice Assistant + Clinical Answer */}
          <div className="space-y-5 lg:col-span-8">
            <VoiceCapturePanel
              onConfirmQuestion={handleConfirmQuestion}
              isSubmitting={guidanceMutation.isPending}
            />

            {statusMessage && (
              <div
                role="status"
                className="rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-950"
              >
                {statusMessage}
              </div>
            )}

            {guidanceMutation.isPending ? (
              <GuidanceSkeleton />
            ) : activeResult ? (
              <GuidanceCard
                result={activeResult}
                ttsClientSide={health?.providers.tts_client_side ?? true}
                isFromOfflineCache={isOfflineResult}
              />
            ) : (
              <section className="rounded-3xl border border-dashed border-slate-200 bg-white/70 p-8 text-center">
                <p className="text-sm font-semibold text-slate-800">
                  Ready for your clinical question
                </p>
                <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-slate-500">
                  Speak or type a question above, confirm the transcript, and receive concise
                  guidance strictly grounded in your uploaded clinical protocols with clickable
                  page citations.
                </p>
              </section>
            )}
          </div>

          {/* Secondary Column: Guideline Library + Compact Recent Guidance */}
          <aside className="space-y-5 lg:col-span-4">
            <GuidelineUploadDrawer
              guidelines={guidelines}
              role={user.role}
              disabled={!isOnline}
            />

            <RecentGuidancePanel
              entries={recentCache}
              onSelect={(response) => {
                setActiveResult(response);
                setIsOfflineResult(!isOnline);
              }}
            />
          </aside>
        </div>
      </main>
    </div>
  );
}
