"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Cpu, ShieldCheck, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { formatDateTime } from "@/lib/utils";
import { Badge, Card, InfoCallout } from "@/components/ui/Primitives";

export default function AdminPage() {
  const { user, hasRole } = useAuth();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"overview" | "agents" | "knowledge" | "models" | "users" | "audit">("overview");
  const [activatingId, setActivatingId] = useState<string | null>(null);

  const isAdmin = hasRole("admin");

  const { data: agentMetrics } = useQuery({
    queryKey: ["admin-agent-metrics"],
    queryFn: () =>
      apiFetch<{
        workflows: {
          total: number;
          completed: number;
          completed_with_warnings: number;
          rejected: number;
          failed: number;
          active: number;
        };
        agents: Array<{
          agent_key: string;
          agent_name: string;
          executions: number;
          succeeded: number;
          failed: number;
          skipped: number;
          retries: number;
          success_rate: number;
          avg_latency_ms: number | null;
          p50_latency_ms: number | null;
          p95_latency_ms: number | null;
        }>;
      }>("/admin/agent-metrics"),
    enabled: isAdmin && tab === "agents",
  });

  const { data: agentsHealth } = useQuery({
    queryKey: ["admin-agents-health"],
    queryFn: () =>
      apiFetch<{
        overall_healthy: boolean;
        items: Array<{
          agent_id: string;
          agent_name: string;
          agent_version: string;
          healthy: boolean;
          status: string;
        }>;
      }>("/admin/agents/health"),
    enabled: isAdmin && tab === "agents",
  });

  const { data: knowledgeSources } = useQuery({
    queryKey: ["admin-knowledge-sources"],
    queryFn: () =>
      apiFetch<{
        items: Array<{
          id: string;
          title: string;
          organization: string;
          source_url: string;
          review_status: string;
          content_version: string;
        }>;
      }>("/admin/knowledge/sources"),
    enabled: isAdmin && tab === "knowledge",
  });

  const { data: screeningRules } = useQuery({
    queryKey: ["admin-screening-rules"],
    queryFn: () =>
      apiFetch<{
        items: Array<{
          id: string;
          rule_key: string;
          rule_version: string;
          source_reference: string;
          approval_status: string;
          active: boolean;
        }>;
      }>("/admin/screening-rules"),
    enabled: isAdmin && tab === "knowledge",
  });

  const { data: health } = useQuery({
    queryKey: ["admin-health"],
    queryFn: () =>
      apiFetch<{
        status: string;
        database: string;
        model_runtime: { ready: boolean; architecture: string; version: string; device: string };
      }>("/health/ready"),
    enabled: isAdmin,
  });

  const { data: analytics } = useQuery({
    queryKey: ["admin-analytics"],
    queryFn: () =>
      apiFetch<{
        total_users: number;
        total_screenings: number;
        completed_screenings: number;
        uncertain_screenings: number;
        avg_inference_duration_ms: number | null;
        privacy_note: string;
      }>("/admin/analytics"),
    enabled: isAdmin,
  });

  const { data: models } = useQuery({
    queryKey: ["admin-models"],
    queryFn: () =>
      apiFetch<{
        runtime_active_version: string;
        items: Array<{
          id: string;
          model_name: string;
          architecture: string;
          version: string;
          artifact_checksum: string;
          activation_status: string;
          is_champion: boolean;
          metrics: { val_macro_f1?: number; parameters?: number };
        }>;
      }>("/admin/models"),
    enabled: isAdmin,
  });

  const { data: users } = useQuery({
    queryKey: ["admin-users"],
    queryFn: () =>
      apiFetch<{
        items: Array<{
          id: string;
          email: string;
          display_name: string;
          account_status: string;
          roles: string[];
          created_at: string;
        }>;
      }>("/admin/users"),
    enabled: isAdmin && tab === "users",
  });

  const { data: auditLogs } = useQuery({
    queryKey: ["admin-audit"],
    queryFn: () =>
      apiFetch<{
        items: Array<{
          id: string;
          actor_email: string | null;
          action: string;
          resource_type: string;
          resource_id: string | null;
          status: string;
          created_at: string;
        }>;
      }>("/admin/audit-logs?limit=50"),
    enabled: isAdmin && tab === "audit",
  });

  if (!user || !isAdmin) {
    return (
      <div className="mx-auto max-w-lg px-4 py-16 text-center">
        <h1 className="text-xl font-semibold">Administrator Access Required</h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Sign in with an administrator account to access operations, model registry, and audit logs.
        </p>
      </div>
    );
  }

  const handleActivateModel = async (id: string) => {
    setActivatingId(id);
    try {
      await apiFetch(`/admin/models/${id}/activate`, { method: "POST" });
      queryClient.invalidateQueries({ queryKey: ["admin-models"] });
      queryClient.invalidateQueries({ queryKey: ["admin-health"] });
    } finally {
      setActivatingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
            <ShieldCheck className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Operations & Governance Console</h1>
            <p className="text-xs text-[var(--text-secondary)]">
              System health, trusted model registry, user governance, and security audit trail.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1">
          {(
            [
              ["overview", "Health & Analytics"],
              ["agents", "Agent Operations"],
              ["knowledge", "Knowledge & Rules"],
              ["models", "Model Registry"],
              ["users", "Users"],
              ["audit", "Audit Logs"],
            ] as const
          ).map(([k, label]) => (
            <button
              key={k}
              type="button"
              onClick={() => setTab(k)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                tab === k
                  ? "bg-[var(--accent)] text-white dark:text-[#0B1110]"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {analytics?.privacy_note && (
        <InfoCallout title="Privacy Boundary">{analytics.privacy_note}</InfoCallout>
      )}

      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs text-[var(--text-secondary)]">Service Status</span>
                <Activity className="h-4 w-4 text-[var(--accent)]" />
              </div>
              <p className="mt-2 text-2xl font-semibold capitalize">{health?.status || "—"}</p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                DB: {health?.database} • Device: {health?.model_runtime.device}
              </p>
            </Card>
            <Card className="p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs text-[var(--text-secondary)]">Registered Users</span>
                <Users className="h-4 w-4 text-[var(--accent)]" />
              </div>
              <p className="mt-2 tabular-nums text-2xl font-semibold">
                {analytics?.total_users ?? "—"}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-[var(--text-secondary)]">Total / Completed Screenings</p>
              <p className="mt-2 tabular-nums text-2xl font-semibold">
                {analytics ? `${analytics.total_screenings} / ${analytics.completed_screenings}` : "—"}
              </p>
            </Card>
            <Card className="p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs text-[var(--text-secondary)]">Mean Inference Time</span>
                <Cpu className="h-4 w-4 text-[var(--accent)]" />
              </div>
              <p className="mt-2 tabular-nums text-2xl font-semibold">
                {analytics?.avg_inference_duration_ms ? `${analytics.avg_inference_duration_ms} ms` : "—"}
              </p>
            </Card>
          </div>
        </div>
      )}

      {tab === "agents" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {[
              { label: "Total Workflows", val: agentMetrics?.workflows.total ?? "—" },
              { label: "Completed", val: agentMetrics?.workflows.completed ?? "—" },
              { label: "With Warnings", val: agentMetrics?.workflows.completed_with_warnings ?? "—" },
              { label: "Rejected", val: agentMetrics?.workflows.rejected ?? "—" },
              { label: "Active Now", val: agentMetrics?.workflows.active ?? "—" },
            ].map((m) => (
              <Card key={m.label} className="p-4">
                <p className="text-xs text-[var(--text-secondary)]">{m.label}</p>
                <p className="mt-1 tabular-nums text-2xl font-semibold">{m.val}</p>
              </Card>
            ))}
          </div>

          <Card className="overflow-x-auto">
            <div className="border-b border-[var(--border)] px-5 py-4">
              <h2 className="text-sm font-semibold">Registered Agents & Live Health (A01–A07)</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]">
                  <th className="px-4 py-2.5">ID</th>
                  <th className="px-4 py-2.5">Agent</th>
                  <th className="px-4 py-2.5">Version</th>
                  <th className="px-4 py-2.5">Health</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {(agentsHealth?.items || []).map((ag) => (
                  <tr key={ag.agent_id}>
                    <td className="px-4 py-2.5 font-mono font-semibold">{ag.agent_id}</td>
                    <td className="px-4 py-2.5 font-medium">{ag.agent_name}</td>
                    <td className="px-4 py-2.5 font-mono text-[var(--text-secondary)]">v{ag.agent_version}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant={ag.healthy ? "success" : "error"}>{ag.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="overflow-x-auto">
            <div className="border-b border-[var(--border)] px-5 py-4">
              <h2 className="text-sm font-semibold">Per-Agent Execution Reliability & Latency</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]">
                  <th className="px-4 py-2.5">Agent</th>
                  <th className="px-4 py-2.5 text-right">Runs</th>
                  <th className="px-4 py-2.5 text-right">Success Rate</th>
                  <th className="px-4 py-2.5 text-right">p50 (ms)</th>
                  <th className="px-4 py-2.5 text-right">p95 (ms)</th>
                  <th className="px-4 py-2.5 text-right">Retries</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {(agentMetrics?.agents || []).map((st) => (
                  <tr key={st.agent_key}>
                    <td className="px-4 py-2.5 font-medium">{st.agent_name}</td>
                    <td className="tabular-nums px-4 py-2.5 text-right">{st.executions}</td>
                    <td className="tabular-nums px-4 py-2.5 text-right">
                      {(st.success_rate * 100).toFixed(1)}%
                    </td>
                    <td className="tabular-nums px-4 py-2.5 text-right">{st.p50_latency_ms ?? "—"}</td>
                    <td className="tabular-nums px-4 py-2.5 text-right">{st.p95_latency_ms ?? "—"}</td>
                    <td className="tabular-nums px-4 py-2.5 text-right">{st.retries}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {tab === "knowledge" && (
        <div className="space-y-6">
          <Card className="overflow-x-auto">
            <div className="border-b border-[var(--border)] px-5 py-4">
              <h2 className="text-sm font-semibold">Curated Medical Knowledge Sources (A04)</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]">
                  <th className="px-4 py-2.5">Title</th>
                  <th className="px-4 py-2.5">Organization</th>
                  <th className="px-4 py-2.5">Version</th>
                  <th className="px-4 py-2.5">Review Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {(knowledgeSources?.items || []).map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-2.5 font-medium">{s.title}</td>
                    <td className="px-4 py-2.5 text-[var(--text-secondary)]">{s.organization}</td>
                    <td className="px-4 py-2.5 font-mono">v{s.content_version}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant={s.review_status === "APPROVED" ? "success" : "warning"}>
                        {s.review_status}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="overflow-x-auto">
            <div className="border-b border-[var(--border)] px-5 py-4">
              <h2 className="text-sm font-semibold">Versioned Screening Rules (A05)</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]">
                  <th className="px-4 py-2.5">Rule Key</th>
                  <th className="px-4 py-2.5">Source Reference</th>
                  <th className="px-4 py-2.5">Approval Status</th>
                  <th className="px-4 py-2.5">Active</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {(screeningRules?.items || []).map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2.5 font-mono font-medium">{r.rule_key}</td>
                    <td className="px-4 py-2.5 text-[var(--text-secondary)]">{r.source_reference}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant={r.approval_status === "CLINICALLY_APPROVED" ? "success" : "warning"}>
                        {r.approval_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">{r.active ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {tab === "models" && (
        <Card className="overflow-hidden">
          <div className="border-b border-[var(--border)] px-5 py-4">
            <h2 className="text-sm font-semibold">Prevalidated Model Registry</h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Only SHA-256 verified artifacts inside the trusted read-only mount can be activated or rolled back.
            </p>
          </div>
          <div className="divide-y divide-[var(--border)]">
            {(models?.items || []).map((m) => (
              <div key={m.id} className="flex flex-wrap items-center justify-between gap-4 p-5">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{m.version}</span>
                    {m.activation_status === "active" && <Badge variant="success">Active</Badge>}
                    {m.is_champion && <Badge variant="accent">Training Champion</Badge>}
                  </div>
                  <p className="font-mono text-xs text-[var(--text-secondary)]">
                    arch: {m.architecture} • sha256: {m.artifact_checksum.slice(0, 16)}… • Val F1:{" "}
                    {m.metrics?.val_macro_f1 ? m.metrics.val_macro_f1.toFixed(4) : "—"}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={m.activation_status === "active" || activatingId === m.id}
                  onClick={() => handleActivateModel(m.id)}
                  className="rounded-lg border border-[var(--border)] px-3.5 py-1.5 text-xs font-medium hover:bg-[var(--bg-primary)] disabled:opacity-40"
                >
                  {m.activation_status === "active"
                    ? "Currently Active"
                    : activatingId === m.id
                    ? "Loading..."
                    : "Activate Version"}
                </button>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "users" && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]">
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Roles</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {(users?.items || []).map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-medium">{u.display_name}</td>
                  <td className="px-4 py-3 text-[var(--text-secondary)]">{u.email}</td>
                  <td className="px-4 py-3">
                    <div className="flex gap-1">
                      {u.roles.map((r) => (
                        <Badge key={r} variant="accent">
                          {r}
                        </Badge>
                      ))}
                    </div>
                  </td>
                  <td className="px-4 py-3">{u.account_status}</td>
                  <td className="px-4 py-3 text-[var(--text-secondary)]">
                    {formatDateTime(u.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {tab === "audit" && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]">
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {(auditLogs?.items || []).map((a) => (
                <tr key={a.id}>
                  <td className="whitespace-nowrap px-4 py-2.5 text-[var(--text-secondary)]">
                    {formatDateTime(a.created_at)}
                  </td>
                  <td className="px-4 py-2.5">{a.actor_email || "anonymous"}</td>
                  <td className="px-4 py-2.5 font-mono">{a.action}</td>
                  <td className="px-4 py-2.5 text-[var(--text-secondary)]">
                    {a.resource_type} {a.resource_id ? `(${a.resource_id.slice(0, 8)})` : ""}
                  </td>
                  <td className="px-4 py-2.5">
                    <Badge variant={a.status === "SUCCESS" ? "success" : "error"}>{a.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
