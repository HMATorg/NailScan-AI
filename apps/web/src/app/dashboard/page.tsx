"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Clock, FileText, GitCompare, Plus, ScanLine } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { formatClassLabel, formatDateTime, formatPercent } from "@/lib/utils";
import type { Screening } from "@/types/api";
import { Badge, Card, ResearchDisclosureBanner } from "@/components/ui/Primitives";

export default function DashboardPage() {
  const { user, loading } = useAuth();

  const { data, isLoading } = useQuery({
    queryKey: ["dashboard-screenings"],
    queryFn: () =>
      apiFetch<{ items: Screening[]; total: number }>("/screenings?page=1&page_size=6"),
    enabled: Boolean(user),
  });

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12">
        <Card className="h-64 animate-pulse" />
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg space-y-4 px-4 py-16 text-center">
        <h1 className="text-2xl font-semibold">Sign in to view your dashboard</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Track saved screenings, compare historical results, and manage your privacy settings.
        </p>
        <div className="flex justify-center gap-3 pt-2">
          <Link href="/login" className="rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-medium text-white dark:text-[#0B1110]">
            Sign in
          </Link>
          <Link href="/screen" className="rounded-lg border border-[var(--border)] px-5 py-2.5 text-sm font-medium">
            Guest Screening
          </Link>
        </div>
      </div>
    );
  }

  const items = data?.items || [];
  const total = data?.total ?? 0;
  const completedCount = items.filter((s) => s.status === "COMPLETED").length;
  const uncertainCount = items.filter((s) => s.outcome === "UNCERTAIN_PREDICTION").length;

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
            Personal Workspace
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">
            Welcome back, {user.display_name}
          </h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/compare"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-sm font-medium hover:bg-[var(--bg-primary)]"
          >
            <GitCompare className="h-4 w-4 text-[var(--accent)]" />
            Compare Screenings
          </Link>
          <Link
            href="/screen"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
          >
            <Plus className="h-4 w-4" />
            New Screening
          </Link>
        </div>
      </div>

      <ResearchDisclosureBanner compact />

      {/* Actual Database-Derived Metrics */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="p-5">
          <p className="text-xs font-medium text-[var(--text-secondary)]">Total Saved Screenings</p>
          <p className="mt-2 tabular-nums text-3xl font-semibold">{total}</p>
        </Card>
        <Card className="p-5">
          <p className="text-xs font-medium text-[var(--text-secondary)]">Completed (Recent)</p>
          <p className="mt-2 tabular-nums text-3xl font-semibold">{completedCount}</p>
        </Card>
        <Card className="p-5">
          <p className="text-xs font-medium text-[var(--text-secondary)]">Uncertain Outcomes (Recent)</p>
          <p className="mt-2 tabular-nums text-3xl font-semibold">{uncertainCount}</p>
        </Card>
      </div>

      {/* Recent Screenings */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent Screenings</h2>
          {total > 0 && (
            <Link href="/history" className="inline-flex items-center gap-1 text-sm font-medium text-[var(--accent)] hover:underline">
              View all history
              <ArrowRight className="h-4 w-4" />
            </Link>
          )}
        </div>

        {isLoading ? (
          <Card className="h-44 animate-pulse" />
        ) : items.length === 0 ? (
          <Card className="flex flex-col items-center justify-center p-12 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--accent-soft)] text-[var(--accent)]">
              <ScanLine className="h-6 w-6" />
            </span>
            <h3 className="mt-4 text-base font-semibold">No screenings recorded yet</h3>
            <p className="mt-1 max-w-md text-sm text-[var(--text-secondary)]">
              Start your first AI-assisted nail screening to view calibrated predictions, Grad-CAM
              visual explanations, and downloadable PDF reports here.
            </p>
            <Link
              href="/screen"
              className="mt-5 inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-medium text-white dark:text-[#0B1110]"
            >
              Start First Screening
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {items.map((s) => (
              <Link key={s.id} href={`/screenings/${s.id}`}>
                <Card className="h-full p-5 transition-colors hover:border-[var(--accent)]">
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant={s.outcome === "UNCERTAIN_PREDICTION" ? "warning" : "accent"}>
                      {(s.outcome || s.status).replace(/_/g, " ")}
                    </Badge>
                    <span className="tabular-nums text-xs font-semibold text-[var(--accent)]">
                      {formatPercent(s.calibrated_confidence, 1)}
                    </span>
                  </div>
                  <h3 className="mt-3 text-base font-semibold">
                    {s.predicted_display_name || formatClassLabel(s.predicted_class)}
                  </h3>
                  <div className="mt-3 flex items-center gap-3 text-xs text-[var(--text-secondary)]">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5" />
                      {formatDateTime(s.created_at)}
                    </span>
                  </div>
                  <div className="mt-3 flex items-center justify-between border-t border-[var(--border)] pt-3 text-xs text-[var(--text-secondary)]">
                    <span>{s.body_site || "Site unspecified"}</span>
                    <span className="inline-flex items-center gap-1 font-medium text-[var(--accent)]">
                      <FileText className="h-3.5 w-3.5" />
                      Inspect
                    </span>
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
