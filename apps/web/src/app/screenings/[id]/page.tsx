"use client";

import React, { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Cpu,
  Download,
  Share2,
  Trash2,
} from "lucide-react";
import { API_BASE, apiFetch } from "@/lib/api";
import { formatClassLabel, formatDateTime, formatPercent } from "@/lib/utils";
import { useAuth } from "@/components/providers";
import type { Screening } from "@/types/api";
import { Badge, Card, InfoCallout, ResearchDisclosureBanner } from "@/components/ui/Primitives";
import { GradCamViewer } from "@/features/results/GradCamViewer";

export default function ScreeningResultPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [deleting, setDeleting] = useState(false);
  const [sharingBusy, setSharingBusy] = useState(false);

  const { data: screening, isLoading, error } = useQuery({
    queryKey: ["screening", id],
    queryFn: () => apiFetch<Screening>(`/screenings/${id}`),
  });

  const handleDelete = async () => {
    if (!confirm("Permanently delete this screening, its images, and reports?")) return;
    setDeleting(true);
    try {
      await apiFetch(`/screenings/${id}`, { method: "DELETE" });
      queryClient.invalidateQueries({ queryKey: ["screenings-history"] });
      router.push(user ? "/history" : "/screen");
    } finally {
      setDeleting(false);
    }
  };

  const handleToggleShare = async () => {
    if (!screening) return;
    setSharingBusy(true);
    try {
      await apiFetch(`/screenings/${id}/share`, {
        method: "PATCH",
        body: JSON.stringify({ shared_for_review: !screening.shared_for_review }),
      });
      queryClient.invalidateQueries({ queryKey: ["screening", id] });
    } finally {
      setSharingBusy(false);
    }
  };

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12">
        <Card className="h-96 animate-pulse p-8" />
      </div>
    );
  }

  if (error || !screening) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-16 text-center">
        <h1 className="text-xl font-semibold">Screening not found or unauthorized</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          This screening record does not exist or belongs to another account.
        </p>
        <Link href="/screen" className="inline-flex items-center gap-2 text-sm font-medium text-[var(--accent)]">
          Start a new screening
        </Link>
      </div>
    );
  }

  const isUncertain = screening.outcome === "UNCERTAIN_PREDICTION";
  const isOwner = Boolean(user && screening.owner_id === user.id);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            href={user ? "/history" : "/screen"}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {user ? "Back to Screening History" : "New Screening"}
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">Screening Result</h1>
            <Badge variant={isUncertain ? "warning" : "accent"}>
              {(screening.outcome || screening.status).replace(/_/g, " ")}
            </Badge>
          </div>
          <p className="font-mono text-xs text-[var(--text-secondary)]">
            ID: {screening.id} • {formatDateTime(screening.created_at)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {screening.status === "COMPLETED" && (
            <a
              href={`${API_BASE}/screenings/${screening.id}/report`}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
            >
              <Download className="h-4 w-4" />
              Download PDF Report
            </a>
          )}
          {isOwner && (
            <button
              type="button"
              disabled={sharingBusy}
              onClick={handleToggleShare}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2 text-sm font-medium hover:bg-[var(--bg-primary)]"
            >
              <Share2 className="h-4 w-4 text-[var(--accent)]" />
              {screening.shared_for_review ? "Shared with Reviewers" : "Share for Review"}
            </button>
          )}
          <button
            type="button"
            disabled={deleting}
            onClick={handleDelete}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2 text-sm font-medium text-[var(--error)] hover:bg-red-500/10"
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </button>
        </div>
      </div>

      <ResearchDisclosureBanner compact />

      {isUncertain && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-50/80 p-4 text-sm text-amber-950 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--warning)]" />
          <div>
            <p className="font-semibold">Uncertain Screening Result (Model Abstained)</p>
            <p className="mt-1">{screening.abstention_message}</p>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Interactive Grad-CAM Viewer */}
        <div className="space-y-6 lg:col-span-7">
          <GradCamViewer
            originalUrl={screening.image_url}
            explanation={screening.explanation}
          />

          {/* Quality Assessment Table */}
          {screening.quality && (
            <Card className="p-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">Image Quality Assessment</h3>
                <Badge
                  variant={
                    screening.quality.status === "ACCEPTED"
                      ? "success"
                      : screening.quality.status === "WARNING"
                      ? "warning"
                      : "error"
                  }
                >
                  {screening.quality.status}
                </Badge>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[var(--text-secondary)]">
                      <th className="py-2 font-medium">Check</th>
                      <th className="py-2 font-medium">Status</th>
                      <th className="py-2 font-medium">Measured</th>
                      <th className="py-2 font-medium">Threshold</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {screening.quality.details.checks.map((chk) => (
                      <tr key={chk.name}>
                        <td className="py-2 font-medium">{formatClassLabel(chk.name)}</td>
                        <td className="py-2">{chk.status}</td>
                        <td className="tabular-nums py-2">{String(chk.measured)}</td>
                        <td className="tabular-nums py-2 text-[var(--text-secondary)]">
                          {String(chk.threshold)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-[11px] text-[var(--text-secondary)]">
                {screening.quality.details.limitation_note}
              </p>
            </Card>
          )}
        </div>

        {/* Right: Predictions, Education, Metadata */}
        <div className="space-y-6 lg:col-span-5">
          <Card className="p-5">
            <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
              Top Model-Predicted Category
            </p>
            <h2 className="mt-1.5 text-xl font-semibold">
              {screening.predicted_display_name || formatClassLabel(screening.predicted_class)}
            </h2>

            <div className="mt-4">
              <div className="flex items-baseline justify-between text-sm">
                <span className="text-[var(--text-secondary)]">Calibrated Model Confidence</span>
                <span className="tabular-nums text-lg font-semibold text-[var(--accent)]">
                  {formatPercent(screening.calibrated_confidence, 1)}
                </span>
              </div>
              <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[var(--bg-primary)]">
                <div
                  className="h-full rounded-full bg-[var(--accent)] transition-all"
                  style={{ width: `${Math.round((screening.calibrated_confidence || 0) * 100)}%` }}
                />
              </div>
              <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
                Confidence reflects temperature-calibrated model probability, not diagnostic certainty
                or disease severity. The model can be confidently wrong on unfamiliar images.
              </p>
            </div>

            {/* Alternative Predictions */}
            <div className="mt-6 border-t border-[var(--border)] pt-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Full Calibrated Distribution
              </h3>
              <ul className="mt-3 space-y-2.5">
                {screening.predictions.map((p) => (
                  <li key={p.class_label} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className={p.ranking === 1 ? "font-semibold" : "text-[var(--text-secondary)]"}>
                        {p.ranking}. {p.display_name || formatClassLabel(p.class_label)}
                      </span>
                      <span className="tabular-nums font-medium">{formatPercent(p.probability, 2)}</span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-primary)]">
                      <div
                        className="h-full rounded-full bg-[var(--accent)]/70"
                        style={{ width: `${Math.max(1, Math.round(p.probability * 100))}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </Card>

          {/* Educational Guidance */}
          {screening.education && (
            <Card className="p-5">
              <h3 className="text-sm font-semibold">Category Overview & Next Steps</h3>
              <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
                {screening.education.summary}
              </p>
              <div className="mt-3 rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-3 text-xs">
                <p className="font-semibold text-[var(--text-primary)]">Recommended Next Step</p>
                <p className="mt-1 text-[var(--text-secondary)]">{screening.education.guidance}</p>
              </div>
            </Card>
          )}

          {/* Runtime Metadata */}
          <Card className="p-5 text-xs text-[var(--text-secondary)]">
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">Execution Metadata</h3>
            <dl className="mt-3 grid grid-cols-2 gap-3">
              <div className="flex items-center gap-2">
                <Cpu className="h-3.5 w-3.5 text-[var(--accent)]" />
                <div>
                  <dt className="text-[11px]">Architecture</dt>
                  <dd className="font-mono font-medium text-[var(--text-primary)]">
                    {screening.model.architecture}
                  </dd>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accent)]" />
                <div>
                  <dt className="text-[11px]">Model Version</dt>
                  <dd className="font-mono font-medium text-[var(--text-primary)]">
                    {screening.model.version}
                  </dd>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Clock className="h-3.5 w-3.5 text-[var(--accent)]" />
                <div>
                  <dt className="text-[11px]">Inference Duration</dt>
                  <dd className="tabular-nums font-medium text-[var(--text-primary)]">
                    {screening.inference_duration_ms ? `${screening.inference_duration_ms} ms` : "—"}
                  </dd>
                </div>
              </div>
              <div>
                <dt className="text-[11px]">Grad-CAM Time</dt>
                <dd className="tabular-nums font-medium text-[var(--text-primary)]">
                  {screening.explanation?.duration_ms ? `${screening.explanation.duration_ms} ms` : "—"}
                </dd>
              </div>
            </dl>
          </Card>

          <InfoCallout title="Healthy Results & Limitations">
            A Healthy Nail prediction does not exclude dermatological or systemic disease. Consult a
            qualified healthcare professional for any concerning nail changes.
          </InfoCallout>
        </div>
      </div>
    </div>
  );
}
