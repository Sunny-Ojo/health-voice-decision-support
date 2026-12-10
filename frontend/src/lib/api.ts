/**
 * Typed HTTP transport layer unwrapping our standardized `{status, message, data}` envelope.
 * Automatically attaches `Authorization: Bearer <token>` when a user is signed in.
 */

import { getStoredAccessToken } from "@/lib/auth";
import type {
  ApiEnvelope,
  AuthSession,
  DecisionSupportResponse,
  GuidelineDocumentSummary,
  HealthData,
  IngestResult,
} from "@/types/clinical";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function requestEnvelope<T>(path: string, init?: RequestInit): Promise<ApiEnvelope<T>> {
  const headers = new Headers(init?.headers);
  const token = getStoredAccessToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  let envelope: ApiEnvelope<T> | null = null;
  try {
    envelope = (await response.json()) as ApiEnvelope<T>;
  } catch {
    // non-JSON response
  }

  if (!response.ok || !envelope || envelope.status === "error") {
    const message =
      envelope?.message || `Request failed with status ${response.status}`;
    throw new ApiError(message, response.status);
  }
  return envelope;
}

export async function loginWithCredentials(
  email: string,
  password: string,
): Promise<ApiEnvelope<AuthSession>> {
  return requestEnvelope<AuthSession>("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export async function fetchHealth(): Promise<ApiEnvelope<HealthData>> {
  return requestEnvelope<HealthData>("/api/v1/health", { cache: "no-store" });
}

export async function listGuidelines(): Promise<ApiEnvelope<GuidelineDocumentSummary[]>> {
  return requestEnvelope<GuidelineDocumentSummary[]>("/api/v1/guidelines", {
    cache: "no-store",
  });
}

export async function ingestGuidelinePdf(
  file: File,
  title?: string,
): Promise<ApiEnvelope<IngestResult>> {
  const form = new FormData();
  form.append("file", file);
  if (title?.trim()) {
    form.append("title", title.trim());
  }
  return requestEnvelope<IngestResult>("/api/v1/guidelines/ingest", {
    method: "POST",
    body: form,
  });
}

export async function deleteGuideline(
  documentId: string,
): Promise<ApiEnvelope<{ document_id: string; chunks_deleted: number }>> {
  return requestEnvelope(`/api/v1/guidelines/${encodeURIComponent(documentId)}`, {
    method: "DELETE",
  });
}

export async function queryGuidance(
  question: string,
): Promise<ApiEnvelope<DecisionSupportResponse>> {
  return requestEnvelope<DecisionSupportResponse>("/api/v1/guidance/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}

export async function synthesizeServerAudio(text: string): Promise<Blob> {
  const headers = new Headers({ "Content-Type": "application/json" });
  const token = getStoredAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_BASE}/api/v1/voice/synthesize`, {
    method: "POST",
    headers,
    body: JSON.stringify({ text }),
  });
  if (!res.ok) {
    throw new ApiError(`TTS synthesis failed (${res.status})`, res.status);
  }
  return res.blob();
}
