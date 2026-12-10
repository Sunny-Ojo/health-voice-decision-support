"use client";

import { useMemo, useState } from "react";

import {
  useDeleteGuidelineMutation,
  useIngestGuidelineMutation,
} from "@/hooks/useClinicalQueries";
import type { GuidelineDocumentSummary, UserRole } from "@/types/clinical";

interface GuidelineUploadDrawerProps {
  guidelines: GuidelineDocumentSummary[];
  role: UserRole;
  disabled?: boolean;
}

export function GuidelineUploadDrawer({
  guidelines,
  role,
  disabled = false,
}: GuidelineUploadDrawerProps) {
  const [title, setTitle] = useState("");
  const [filterText, setFilterText] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);

  const ingestMutation = useIngestGuidelineMutation();
  const deleteMutation = useDeleteGuidelineMutation();

  const filteredGuidelines = useMemo(() => {
    const searchQuery = filterText.trim().toLowerCase();
    if (!searchQuery) return guidelines;
    return guidelines.filter((guideline) =>
      guideline.guideline_title.toLowerCase().includes(searchQuery),
    );
  }, [guidelines, filterText]);

  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setStatusMessage(null);
    setIsError(false);
    try {
      const envelope = await ingestMutation.mutateAsync({ file, title });
      setStatusMessage(envelope.message);
      setTitle("");
    } catch (err) {
      setIsError(true);
      setStatusMessage(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      event.target.value = "";
    }
  };

  const handleDelete = async (documentId: string) => {
    setStatusMessage(null);
    setIsError(false);
    try {
      const envelope = await deleteMutation.mutateAsync(documentId);
      setStatusMessage(envelope.message);
    } catch (err) {
      setIsError(true);
      setStatusMessage(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  const isAdmin = role === "clinical_admin";
  const busy = disabled || !isAdmin || ingestMutation.isPending;

  return (
    <section className="rounded-3xl border border-slate-200/90 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-bold tracking-tight text-slate-950">
            Approved Guideline Library
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            WHO or national protocol PDFs used for grounding.
          </p>
        </div>
        <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-teal-50 px-2 text-xs font-bold text-teal-800 ring-1 ring-inset ring-teal-200/80">
          {guidelines.length}
        </span>
      </div>

      {/* Upload Controls (RBAC-gated to authenticated clinical_admin) */}
      {isAdmin ? (
        <div className="mt-4 space-y-2.5 rounded-2xl border border-dashed border-slate-200 bg-slate-50/70 p-3.5">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Optional title (e.g., WHO IMCI 2024)"
            disabled={busy}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/15"
          />
          <label
            className={`flex w-full cursor-pointer items-center justify-center gap-2 rounded-xl px-3.5 py-2.5 text-xs font-semibold text-white transition ${
              busy ? "cursor-not-allowed bg-slate-400" : "bg-teal-700 hover:bg-teal-800"
            }`}
          >
            <svg
              className="h-4 w-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            <span>
              {ingestMutation.isPending ? "Indexing Clinical PDF..." : "Upload Clinical PDF"}
            </span>
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={handleFileChange}
              disabled={busy}
              className="hidden"
            />
          </label>
        </div>
      ) : (
        <p className="mt-3 rounded-2xl border border-slate-200/80 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
          Read-only for <strong className="font-semibold text-slate-800">Frontline Staff</strong>.
          Only authenticated Clinical Admins can add or remove approved protocols.
        </p>
      )}

      {statusMessage && (
        <p
          className={`mt-3 rounded-xl px-3 py-2 text-xs font-medium ${
            isError ? "bg-red-50 text-red-800" : "bg-emerald-50 text-emerald-900"
          }`}
        >
          {statusMessage}
        </p>
      )}

      {/* Searchable, Bounded-Height Indexed Guidelines List */}
      <div className="mt-4 space-y-2.5">
        {guidelines.length > 3 && (
          <input
            type="search"
            value={filterText}
            onChange={(e) => setFilterText(e.target.value)}
            placeholder="Filter guidelines..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none"
          />
        )}

        {filteredGuidelines.length > 0 ? (
          <ul className="max-h-56 space-y-2 overflow-y-auto pr-0.5">
            {filteredGuidelines.map((doc) => (
              <li
                key={doc.document_id}
                className="flex items-center justify-between gap-2 rounded-2xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <p className="truncate font-semibold text-slate-900">{doc.guideline_title}</p>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    {doc.page_count} pages · {doc.chunk_count} chunks
                  </p>
                </div>
                {isAdmin && (
                  <button
                    type="button"
                    onClick={() => handleDelete(doc.document_id)}
                    disabled={disabled || deleteMutation.isPending}
                    className="shrink-0 rounded-lg px-2 py-1 text-[11px] font-semibold text-slate-500 transition hover:bg-red-50 hover:text-red-700 disabled:opacity-40"
                  >
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <div className="rounded-2xl border border-slate-100 bg-slate-50/60 p-4 text-center text-xs text-slate-500">
            {guidelines.length === 0
              ? "No approved PDFs indexed yet. Upload a WHO or national guideline PDF to begin."
              : "No guidelines match your filter."}
          </div>
        )}
      </div>
    </section>
  );
}
