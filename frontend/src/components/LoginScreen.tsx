"use client";

import { useState } from "react";

import { loginWithCredentials } from "@/lib/api";
import { saveAuthSession } from "@/lib/auth";

export function LoginScreen() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!email.trim() || !password) return;
    setSubmitting(true);
    setError(null);
    try {
      const envelope = await loginWithCredentials(email.trim(), password);
      if (envelope.data) {
        saveAuthSession(envelope.data);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed. Check backend connection.");
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string, demoPassword: string) => {
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError(null);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-b from-teal-50/70 via-slate-50 to-slate-100 px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        {/* Clinical Brand Header */}
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-700 text-white shadow-md shadow-teal-700/20">
            <svg
              className="h-6 w-6"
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
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-950">
            HealthVoice Clinical Support
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Sign in with your clinic staff or clinical admin account
          </p>
        </div>

        {/* Sign-in Card */}
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-3xl border border-slate-200/90 bg-white p-6 shadow-sm sm:p-7"
        >
          <div>
            <label htmlFor="clinic-email" className="block text-xs font-semibold text-slate-700">
              Clinic Email
            </label>
            <input
              id="clinic-email"
              type="email"
              required
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@clinic.local"
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/80 px-3.5 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none focus:ring-4 focus:ring-teal-600/15"
            />
          </div>

          <div>
            <label
              htmlFor="clinic-password"
              className="block text-xs font-semibold text-slate-700"
            >
              Password
            </label>
            <input
              id="clinic-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/80 px-3.5 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none focus:ring-4 focus:ring-teal-600/15"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-800"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-teal-700 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:bg-slate-300"
          >
            {submitting ? "Signing in..." : "Sign In to Clinic Workspace"}
          </button>

          {/* Default Local Credentials Helper */}
          <div className="border-t border-slate-100 pt-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Default Local Credentials (Click to Fill)
            </p>
            <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => fillDemo("admin@clinic.local", "Admin@1234")}
                className="rounded-2xl border border-teal-200/80 bg-teal-50/50 p-3 text-left transition hover:bg-teal-50"
              >
                <p className="text-xs font-bold text-teal-950">Clinical Admin</p>
                <p className="mt-0.5 truncate text-[11px] text-teal-800">admin@clinic.local</p>
                <p className="mt-0.5 text-[10px] text-slate-500">Upload PDFs + Query</p>
              </button>

              <button
                type="button"
                onClick={() => fillDemo("staff@clinic.local", "Staff@1234")}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:bg-slate-100/80"
              >
                <p className="text-xs font-bold text-slate-900">Frontline Staff</p>
                <p className="mt-0.5 truncate text-[11px] text-slate-600">staff@clinic.local</p>
                <p className="mt-0.5 text-[10px] text-slate-500">Query &amp; Citations Only</p>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
