/**
 * Client-side Auth Session Store (localStorage + useSyncExternalStore).
 */

import type { AuthSession } from "@/types/clinical";

const AUTH_STORAGE_KEY = "hv_auth_session_v1";
const AUTH_EVENT = "hv-auth-session-updated";

export function getAuthSessionRaw(): string {
  if (typeof window === "undefined") return "";
  try {
    return window.localStorage.getItem(AUTH_STORAGE_KEY) ?? "";
  } catch {
    return "";
  }
}

export function subscribeAuthSession(callback: () => void): () => void {
  window.addEventListener(AUTH_EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(AUTH_EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

export function getStoredAccessToken(): string | null {
  const raw = getAuthSessionRaw();
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as AuthSession;
    return parsed?.access_token ?? null;
  } catch {
    return null;
  }
}

export function saveAuthSession(session: AuthSession): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    window.dispatchEvent(new Event(AUTH_EVENT));
  } catch {
    // ignore storage errors
  }
}

export function clearAuthSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(AUTH_STORAGE_KEY);
    window.dispatchEvent(new Event(AUTH_EVENT));
  } catch {
    // ignore storage errors
  }
}
