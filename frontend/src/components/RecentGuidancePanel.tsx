"use client";

import { useMemo, useState } from "react";

import { clearCachedGuidance, removeCachedGuidance } from "@/lib/offlineCache";
import type { CachedGuidanceEntry, DecisionSupportResponse } from "@/types/clinical";

interface RecentGuidancePanelProps {
  entries: CachedGuidanceEntry[];
  onSelect: (response: DecisionSupportResponse) => void;
}

type HistoryFilter = "all" | "grounded" | "escalated" | "refused";

function formatShortTime(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export function RecentGuidancePanel({ entries, onSelect }: RecentGuidancePanelProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<HistoryFilter>("all");

  const filteredEntries = useMemo(() => {
    const searchQuery = search.trim().toLowerCase();
    return entries.filter((entry) => {
      const answerData = entry.response;
      if (filter === "grounded" && !answerData.grounded) return false;
      if (filter === "escalated" && !answerData.safety.requires_escalation) return false;
      if (filter === "refused" && !answerData.refused) return false;
      if (!searchQuery) return true;
      const citationLabels = answerData.citations.map((citation) => citation.label).join(" ");
      return `${answerData.question} ${answerData.answer} ${citationLabels}`
        .toLowerCase()
        .includes(searchQuery);
    });
  }, [entries, search, filter]);

  const previewEntries = entries.slice(0, 3);

  return (
    <>
      {/* Compact Sidebar Card (Capped at 3 items so sidebar never bloats) */}
      <section className="rounded-3xl border border-slate-200/90 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold tracking-tight text-slate-950">Recent Guidance</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Cached locally for offline clinic recall.
            </p>
          </div>
          {entries.length > 0 && (
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="rounded-xl bg-teal-50 px-2.5 py-1.5 text-[11px] font-semibold text-teal-800 transition hover:bg-teal-100"
            >
              History ({entries.length})
            </button>
          )}
        </div>

        {previewEntries.length > 0 ? (
          <ul className="mt-3 space-y-2">
            {previewEntries.map((entry) => (
              <li key={entry.id}>
                <button
                  type="button"
                  onClick={() => onSelect(entry.response)}
                  className="w-full rounded-2xl border border-slate-100 bg-slate-50/70 p-3 text-left transition hover:border-teal-200 hover:bg-teal-50/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-xs font-semibold text-slate-900">
                      {entry.response.question}
                    </p>
                    {entry.response.safety.requires_escalation && (
                      <span
                        title="Escalated"
                        className="h-2 w-2 shrink-0 rounded-full bg-red-600"
                      />
                    )}
                  </div>
                  <div className="mt-1 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                    <span className="truncate font-medium text-teal-800">
                      {entry.response.citations[0]?.label ??
                        (entry.response.refused ? "Refused safely" : "Cached")}
                    </span>
                    <span className="shrink-0 text-[10px] text-slate-400">
                      {formatShortTime(entry.cachedAt)}
                    </span>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 rounded-2xl border border-slate-100 bg-slate-50/60 p-4 text-center text-xs text-slate-500">
            Recent clinical answers will appear here automatically for offline access.
          </p>
        )}

        {entries.length > 3 && (
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="mt-3 w-full rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            Search all {entries.length} cached answers
          </button>
        )}
      </section>

      {/* Slide-Over Full History & Search Drawer */}
      {drawerOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Clinical guidance history"
          className="fixed inset-0 z-50 flex justify-end bg-slate-950/35 backdrop-blur-xs"
        >
          <div className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-bold text-slate-950">
                  Guidance History ({entries.length})
                </h3>
                <p className="text-xs text-slate-500">Searchable offline shift cache</p>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="rounded-xl px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100"
              >
                Close
              </button>
            </div>

            {/* Search + Filter Controls */}
            <div className="space-y-3 border-b border-slate-100 px-5 py-3.5">
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter by symptom, drug, or guideline..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-600/15"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-1.5">
                  {(["all", "grounded", "escalated", "refused"] as const).map((tab) => (
                    <button
                      key={tab}
                      type="button"
                      onClick={() => setFilter(tab)}
                      className={`rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize transition ${
                        filter === tab
                          ? "bg-teal-700 text-white"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                    >
                      {tab}
                    </button>
                  ))}
                </div>
                {entries.length > 0 && (
                  <button
                    type="button"
                    onClick={() => clearCachedGuidance()}
                    className="text-[11px] font-semibold text-red-600 hover:underline"
                  >
                    Clear all
                  </button>
                )}
              </div>
            </div>

            {/* Scrollable Results */}
            <div className="flex-1 overflow-y-auto p-4">
              {filteredEntries.length > 0 ? (
                <ul className="space-y-2.5">
                  {filteredEntries.map((entry) => (
                    <li
                      key={entry.id}
                      className="group flex items-start gap-2 rounded-2xl border border-slate-100 bg-slate-50/70 p-3 transition hover:border-teal-200 hover:bg-teal-50/40"
                    >
                      <button
                        type="button"
                        onClick={() => {
                          onSelect(entry.response);
                          setDrawerOpen(false);
                        }}
                        className="min-w-0 flex-1 text-left"
                      >
                        <p className="line-clamp-2 text-xs font-semibold text-slate-900">
                          {entry.response.question}
                        </p>
                        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                          <span className="truncate font-medium text-teal-800">
                            {entry.response.citations[0]?.label ??
                              (entry.response.refused ? "Refused safely" : "Cached")}
                          </span>
                          {entry.response.safety.requires_escalation && (
                            <span className="rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-bold text-red-800">
                              Escalated
                            </span>
                          )}
                          <span className="ml-auto text-[10px] text-slate-400">
                            {formatShortTime(entry.cachedAt)}
                          </span>
                        </div>
                      </button>
                      <button
                        type="button"
                        aria-label="Remove cached entry"
                        onClick={() => removeCachedGuidance(entry.id)}
                        className="rounded-lg px-1.5 py-0.5 text-xs text-slate-400 hover:bg-red-50 hover:text-red-600"
                      >
                        ×
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="py-10 text-center text-xs text-slate-500">
                  No cached guidance matches your filter.
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
