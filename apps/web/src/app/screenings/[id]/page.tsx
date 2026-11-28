"use client";

import React, { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Clock,
  Cpu,
  Download,
  ExternalLink,
  Eye,
  FileJson,
  FileText,
  RefreshCw,
  Share2,
  Stethoscope,
  Trash2,
} from "lucide-react";
import { API_BASE, apiFetch } from "@/lib/api";
import { formatClassLabel, formatDateTime, formatPercent } from "@/lib/utils";
import { useAuth } from "@/components/providers";
import type { Screening, WorkflowDetail } from "@/types/api";
import { Badge, Card } from "@/components/ui/Primitives";
import { GradCamViewer } from "@/features/results/GradCamViewer";

type ResultTab =
  | "overview"
  | "quality"
  | "explanation"
  | "knowledge"
  | "guidance"
  | "agents"
  | "reports";

export default function ScreeningResultPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [tab, setTab] = useState<ResultTab>("overview");
  const [deleting, setDeleting] = useState(false);
  const [sharingBusy, setSharingBusy] = useState(false);
  const [retrying, setRetrying] = useState(false);

  const { data: screening, isLoading, error } = useQuery({
    queryKey: ["screening", id],
    queryFn: () => apiFetch<Screening>(`/screenings/${id}`),
  });

  const { data: workflow } = useQuery({
    queryKey: ["screening-workflow", id],
    queryFn: () => apiFetch<WorkflowDetail>(`/screenings/${id}/workflow`),
    retry: false,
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

  const handleRetryWorkflow = async () => {
    setRetrying(true);
    try {
      await apiFetch(`/screenings/${id}/workflow/retry?sync=true`, { method: "POST" });
      queryClient.invalidateQueries({ queryKey: ["screening", id] });
      queryClient.invalidateQueries({ queryKey: ["screening-workflow", id] });
    } finally {
      setRetrying(false);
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
  const knowledge = workflow?.state?.knowledge_result;
  const guidance = workflow?.state?.screening_guidance_result;
  const reportInfo = workflow?.state?.report_result;

  const tabs: Array<{ key: ResultTab; label: string }> = [
    { key: "overview", label: "Overview" },
    { key: "quality", label: "Image Quality" },
    { key: "explanation", label: "AI Explanation" },
    { key: "knowledge", label: "Condition Info" },
    { key: "guidance", label: "Screening Guidance" },
    { key: "agents", label: "Agent Activity" },
    { key: "reports", label: "Reports" },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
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
            {workflow && (
              <Badge variant="neutral">
                Workflow v{workflow.workflow_version} • {workflow.status}
              </Badge>
            )}
          </div>
          <p className="font-mono text-xs text-[var(--text-secondary)]">
            ID: {screening.id} • {formatDateTime(screening.created_at)}
            {workflow?.trace_id ? ` • Trace: ${workflow.trace_id}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {screening.status === "COMPLETED" && (
            <a
              href={`${API_BASE}/screenings/${screening.id}/report`}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
            >
              <Download className="h-4 w-4" />
              Download PDF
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
              {screening.shared_for_review ? "Shared" : "Share for Review"}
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

      {/* Unified Tab Bar */}
      <div className="flex gap-1 overflow-x-auto rounded-xl border border-[var(--border)] bg-[var(--surface)] p-1.5">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`whitespace-nowrap rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
              tab === t.key
                ? "bg-[var(--accent)] text-white dark:text-[#0B1110]"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-primary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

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

      {/* TAB 1: OVERVIEW */}
      {tab === "overview" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <GradCamViewer originalUrl={screening.image_url} explanation={screening.explanation} />
          </div>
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
              </div>

              <div className="mt-6 border-t border-[var(--border)] pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                  Calibrated Class Distribution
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

            {guidance && (
              <Card className="p-5">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
                    <Stethoscope className="h-4 w-4 text-[var(--accent)]" />
                    Consultation Guidance
                  </span>
                  <Badge
                    variant={
                      guidance.attention_category === "URGENT_MEDICAL_ATTENTION"
                        ? "error"
                        : guidance.attention_category === "PROMPT_PROFESSIONAL_REVIEW"
                        ? "warning"
                        : "accent"
                    }
                  >
                    {guidance.attention_category.replace(/_/g, " ")}
                  </Badge>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                  {guidance.consultation_recommendation}
                </p>
              </Card>
            )}

            <Card className="p-5 text-xs text-[var(--text-secondary)]">
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">Execution Summary</h3>
              <dl className="mt-3 grid grid-cols-2 gap-3">
                <div className="flex items-center gap-2">
                  <Cpu className="h-3.5 w-3.5 text-[var(--accent)]" />
                  <div>
                    <dt className="text-[11px]">Model</dt>
                    <dd className="font-mono font-medium text-[var(--text-primary)]">
                      {screening.model.version}
                    </dd>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Clock className="h-3.5 w-3.5 text-[var(--accent)]" />
                  <div>
                    <dt className="text-[11px]">Inference</dt>
                    <dd className="tabular-nums font-medium text-[var(--text-primary)]">
                      {screening.inference_duration_ms ? `${screening.inference_duration_ms} ms` : "—"}
                    </dd>
                  </div>
                </div>
              </dl>
            </Card>
          </div>
        </div>
      )}

      {/* TAB 2: IMAGE QUALITY */}
      {tab === "quality" && (
        <Card className="p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">A01 — Image Quality Assessment</h2>
            <Badge
              variant={
                screening.quality?.status === "ACCEPTED"
                  ? "success"
                  : screening.quality?.status === "WARNING"
                  ? "warning"
                  : "error"
              }
            >
              {screening.quality?.status || "UNAVAILABLE"}
            </Badge>
          </div>
          {screening.quality?.details?.checks ? (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[var(--text-secondary)]">
                    <th className="py-2">Check</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Measured</th>
                    <th className="py-2">Threshold</th>
                    <th className="py-2">Guidance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {screening.quality.details.checks.map((chk) => (
                    <tr key={chk.name}>
                      <td className="py-2.5 font-medium">{formatClassLabel(chk.name)}</td>
                      <td className="py-2.5">{chk.status}</td>
                      <td className="tabular-nums py-2.5">{String(chk.measured)}</td>
                      <td className="tabular-nums py-2.5 text-[var(--text-secondary)]">
                        {String(chk.threshold)}
                      </td>
                      <td className="py-2.5 text-[var(--text-secondary)]">{chk.guidance || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="mt-3 text-sm text-[var(--text-secondary)]">No quality check details recorded.</p>
          )}
        </Card>
      )}

      {/* TAB 3: AI EXPLANATION */}
      {tab === "explanation" && (
        <div className="space-y-4">
          <GradCamViewer originalUrl={screening.image_url} explanation={screening.explanation} />
        </div>
      )}

      {/* TAB 4: CONDITION INFORMATION & VERIFIED CITATIONS (A04) */}
      {tab === "knowledge" && (
        <Card className="space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[var(--accent)]" />
              <h2 className="text-base font-semibold">A04 — Verified Condition Information</h2>
            </div>
            <Badge variant={knowledge?.knowledge_status === "AVAILABLE" ? "success" : "warning"}>
              {knowledge?.knowledge_status || "UNAVAILABLE"}
            </Badge>
          </div>

          {knowledge && knowledge.knowledge_status === "AVAILABLE" ? (
            <>
              <div>
                <h3 className="text-lg font-semibold">{knowledge.condition_name}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {knowledge.educational_summary}
                </p>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                {knowledge.possible_causes.length > 0 && (
                  <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                      Possible Causes
                    </h4>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[var(--text-primary)]">
                      {knowledge.possible_causes.map((c) => (
                        <li key={c}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {knowledge.common_symptoms.length > 0 && (
                  <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                      Common Visual & Physical Features
                    </h4>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[var(--text-primary)]">
                      {knowledge.common_symptoms.map((c) => (
                        <li key={c}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {knowledge.general_precautions.length > 0 && (
                  <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4 md:col-span-2">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                      General Precautions
                    </h4>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[var(--text-primary)]">
                      {knowledge.general_precautions.map((c) => (
                        <li key={c}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* Verified Citations */}
              <div className="border-t border-[var(--border)] pt-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                  Verified Medical References ({knowledge.citations.length})
                </h4>
                <ul className="mt-2 space-y-2 text-xs">
                  {knowledge.citations.map((cit) => (
                    <li
                      key={cit.source_id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border)] px-3 py-2"
                    >
                      <div>
                        <p className="font-medium text-[var(--text-primary)]">{cit.title}</p>
                        <p className="text-[var(--text-secondary)]">
                          {cit.organization} • Reviewed ({cit.review_status})
                        </p>
                      </div>
                      <a
                        href={cit.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-[var(--accent)] hover:underline"
                      >
                        Source
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            </>
          ) : (
            <p className="text-sm text-[var(--text-secondary)]">
              {knowledge?.limitations ||
                screening.education?.summary ||
                "Condition-specific educational information is not available for this screening."}
            </p>
          )}
        </Card>
      )}

      {/* TAB 5: SCREENING GUIDANCE (A05) */}
      {tab === "guidance" && (
        <Card className="space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Stethoscope className="h-4 w-4 text-[var(--accent)]" />
              <h2 className="text-base font-semibold">A05 — Screening & Consultation Guidance</h2>
            </div>
            {guidance && (
              <Badge
                variant={
                  guidance.attention_category === "URGENT_MEDICAL_ATTENTION"
                    ? "error"
                    : guidance.attention_category === "PROMPT_PROFESSIONAL_REVIEW"
                    ? "warning"
                    : "accent"
                }
              >
                {guidance.attention_category.replace(/_/g, " ")}
              </Badge>
            )}
          </div>

          {guidance ? (
            <>
              <p className="text-sm leading-relaxed text-[var(--text-primary)]">
                {guidance.consultation_recommendation}
              </p>

              {guidance.safety_warnings.length > 0 && (
                <div className="rounded-lg border border-amber-500/30 bg-amber-50/70 p-4 text-xs text-amber-950 dark:bg-amber-950/30 dark:text-amber-200">
                  <p className="font-semibold">Safety Considerations</p>
                  <ul className="mt-1 list-disc space-y-1 pl-4">
                    {guidance.safety_warnings.map((w) => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid gap-4 text-xs md:grid-cols-2">
                <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                  <p className="font-semibold text-[var(--text-primary)]">Reported Symptoms Considered</p>
                  <p className="mt-1.5 text-[var(--text-secondary)]">
                    {guidance.reported_symptoms_considered.length > 0
                      ? guidance.reported_symptoms_considered.join(", ")
                      : "None reported"}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                  <p className="font-semibold text-[var(--text-primary)]">Applied Rules & Version</p>
                  <p className="mt-1.5 font-mono text-[var(--text-secondary)]">
                    {guidance.rule_ids_applied.join(", ")} (v{guidance.screening_rule_version})
                  </p>
                </div>
              </div>
            </>
          ) : (
            <p className="text-sm text-[var(--text-secondary)]">
              Run the multi-agent workflow to generate rule-based consultation guidance.
            </p>
          )}
        </Card>
      )}

      {/* TAB 6: AGENT ACTIVITY TIMELINE (A07) */}
      {tab === "agents" && (
        <Card className="space-y-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-[var(--accent)]" />
              <h2 className="text-base font-semibold">A07 — Multi-Agent Execution Timeline</h2>
            </div>
            <button
              type="button"
              disabled={retrying}
              onClick={handleRetryWorkflow}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-primary)]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${retrying ? "animate-spin" : ""}`} />
              Resume / Retry Unfinished Agents
            </button>
          </div>

          {workflow && workflow.agents.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[var(--text-secondary)]">
                    <th className="py-2">Agent</th>
                    <th className="py-2">Version</th>
                    <th className="py-2">Status</th>
                    <th className="py-2 text-right">Duration</th>
                    <th className="py-2">Evidence / Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {workflow.agents.map((ag) => (
                    <tr key={ag.execution_id}>
                      <td className="py-2.5 font-medium">{ag.agent_name}</td>
                      <td className="py-2.5 font-mono text-[var(--text-secondary)]">v{ag.agent_version}</td>
                      <td className="py-2.5">
                        <Badge
                          variant={
                            ag.status === "SUCCEEDED"
                              ? "success"
                              : ag.status === "SKIPPED"
                              ? "neutral"
                              : "error"
                          }
                        >
                          {ag.status}
                        </Badge>
                      </td>
                      <td className="tabular-nums py-2.5 text-right">
                        {ag.duration_ms !== null ? `${ag.duration_ms} ms` : "—"}
                      </td>
                      <td className="py-2.5 text-[var(--text-secondary)]">
                        {ag.errors.length > 0
                          ? ag.errors.join("; ")
                          : ag.warnings.length > 0
                          ? ag.warnings.join("; ")
                          : ag.evidence_references.slice(0, 2).join(", ") || "OK"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-[var(--text-secondary)]">
              No multi-agent execution trace recorded for this legacy screening.
            </p>
          )}
        </Card>
      )}

      {/* TAB 7: REPORTS (A06) */}
      {tab === "reports" && (
        <Card className="space-y-4 p-6">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[var(--accent)]" />
            <h2 className="text-base font-semibold">A06 — Consolidated Screening Reports</h2>
          </div>
          <p className="text-sm text-[var(--text-secondary)]">
            Download the formatted PDF report or the structured machine-readable JSON report
            consolidating all verified agent outputs.
          </p>
          <div className="flex flex-wrap gap-3">
            <a
              href={`${API_BASE}/screenings/${screening.id}/report`}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
            >
              <Download className="h-4 w-4" />
              Download PDF Report
            </a>
            {reportInfo?.json_reference && (
              <a
                href={`${API_BASE}/screenings/${screening.id}/report/json`}
                className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] px-4 py-2.5 text-sm font-medium hover:bg-[var(--bg-primary)]"
              >
                <FileJson className="h-4 w-4 text-[var(--accent)]" />
                Download Structured JSON
              </a>
            )}
          </div>
          {reportInfo && (
            <div className="grid gap-3 pt-2 text-xs md:grid-cols-2">
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-3">
                <p className="font-semibold">Included Sections</p>
                <p className="mt-1 text-[var(--text-secondary)]">
                  {reportInfo.included_sections.join(", ")}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-3">
                <p className="font-semibold">Unavailable Sections</p>
                <p className="mt-1 text-[var(--text-secondary)]">
                  {reportInfo.unavailable_sections.length > 0
                    ? reportInfo.unavailable_sections.join(", ")
                    : "None (complete report)"}
                </p>
              </div>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
