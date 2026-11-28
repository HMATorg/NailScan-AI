"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { Badge, Card } from "@/components/ui/Primitives";

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [retainDefault, setRetainDefault] = useState(true);
  const [allowAnalytics, setAllowAnalytics] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name);
      setRetainDefault(user.retain_screenings_default);
      setAllowAnalytics(user.allow_research_analytics);
    }
  }, [user]);

  if (!user) {
    return (
      <div className="mx-auto max-w-md px-4 py-16 text-center text-sm text-[var(--text-secondary)]">
        Please sign in to manage your profile and privacy preferences.
      </div>
    );
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(false);
    await apiFetch("/auth/me", {
      method: "PATCH",
      body: JSON.stringify({
        display_name: displayName,
        retain_screenings_default: retainDefault,
        allow_research_analytics: allowAnalytics,
      }),
    });
    await refreshUser();
    setSaved(true);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-10 sm:px-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
          Account & Privacy
        </p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">Profile & Privacy Preferences</h1>
      </div>

      <Card className="p-6">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-4">
          <div>
            <p className="text-sm font-semibold">{user.email}</p>
            <p className="text-xs text-[var(--text-secondary)]">Account status: {user.account_status}</p>
          </div>
          <div className="flex gap-1.5">
            {user.roles.map((r) => (
              <Badge key={r} variant="accent">
                {r}
              </Badge>
            ))}
          </div>
        </div>

        <form onSubmit={handleSave} className="space-y-5">
          <div>
            <label htmlFor="displayName" className="block text-sm font-medium">
              Display name
            </label>
            <input
              id="displayName"
              type="text"
              required
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] px-3.5 py-2 text-sm"
            />
          </div>

          <label className="flex items-start gap-3 text-sm">
            <input
              type="checkbox"
              checked={retainDefault}
              onChange={(e) => setRetainDefault(e.target.checked)}
              className="mt-1 h-4 w-4 accent-[var(--accent)]"
            />
            <span>
              <strong className="block font-medium">Save screenings to personal history by default</strong>
              <span className="text-xs text-[var(--text-secondary)]">
                You can still delete any screening and its stored images permanently at any time.
              </span>
            </span>
          </label>

          <label className="flex items-start gap-3 text-sm">
            <input
              type="checkbox"
              checked={allowAnalytics}
              onChange={(e) => setAllowAnalytics(e.target.checked)}
              className="mt-1 h-4 w-4 accent-[var(--accent)]"
            />
            <span>
              <strong className="block font-medium">Include anonymized counts in aggregate operational analytics</strong>
              <span className="text-xs text-[var(--text-secondary)]">
                Private nail photographs are never exposed to administrators or analytics providers.
              </span>
            </span>
          </label>

          <div className="flex items-center gap-3 pt-2">
            <button
              type="submit"
              className="rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
            >
              Save Preferences
            </button>
            {saved && <span className="text-xs font-medium text-[var(--success)]">Preferences saved.</span>}
          </div>
        </form>
      </Card>
    </div>
  );
}
