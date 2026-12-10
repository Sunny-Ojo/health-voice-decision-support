/**
 * Local Offline Guidance Cache (Repository Pattern over localStorage).
 *
 * Enables low-connectivity resilience: recently retrieved clinical guidance
 * (with citations & safety banners) remains accessible even when offline.
 */

import type { CachedGuidanceEntry, DecisionSupportResponse } from "@/types/clinical";

const STORAGE_KEY = "hv_recent_guidance_v1";
const MAX_ENTRIES = 25;
const CACHE_EVENT = "hv-guidance-cache-updated";

export function getCachedGuidanceRaw(): string {
  if (typeof window === "undefined") return "[]";
  try {
    return window.localStorage.getItem(STORAGE_KEY) ?? "[]";
  } catch {
    return "[]";
  }
}

export function subscribeCachedGuidance(callback: () => void): () => void {
  window.addEventListener(CACHE_EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(CACHE_EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

export function loadCachedGuidance(): CachedGuidanceEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as CachedGuidanceEntry[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveCachedGuidance(response: DecisionSupportResponse): CachedGuidanceEntry[] {
  if (typeof window === "undefined") return [];
  const existing = loadCachedGuidance();
  const normalizedQ = response.question.trim().toLowerCase();
  const filtered = existing.filter(
    (entry) => entry.response.question.trim().toLowerCase() !== normalizedQ,
  );
  const next: CachedGuidanceEntry[] = [
    {
      id: `${Date.now()}`,
      cachedAt: new Date().toISOString(),
      response,
    },
    ...filtered,
  ].slice(0, MAX_ENTRIES);

  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    window.dispatchEvent(new Event(CACHE_EVENT));
  } catch {
    // ignore storage quota errors
  }
  return next;
}

export function removeCachedGuidance(id: string): void {
  if (typeof window === "undefined") return;
  const next = loadCachedGuidance().filter((entry) => entry.id !== id);
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    window.dispatchEvent(new Event(CACHE_EVENT));
  } catch {
    // ignore storage errors
  }
}

export function clearCachedGuidance(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
    window.dispatchEvent(new Event(CACHE_EVENT));
  } catch {
    // ignore storage errors
  }
}

export function findOfflineMatch(question: string): CachedGuidanceEntry | null {
  const tokens = question
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((t) => t.length >= 3);
  if (tokens.length === 0) return null;

  const entries = loadCachedGuidance();
  let bestEntry: CachedGuidanceEntry | null = null;
  let bestOverlap = 0;

  for (const entry of entries) {
    const haystack = `${entry.response.question} ${entry.response.answer}`.toLowerCase();
    const overlap = tokens.filter((t) => haystack.includes(t)).length;
    if (overlap > bestOverlap) {
      bestOverlap = overlap;
      bestEntry = entry;
    }
  }
  return bestOverlap >= Math.min(2, tokens.length) ? bestEntry : null;
}
