"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Eye, Search, Trash2 } from "lucide-react";
import { API_BASE, apiFetch } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { formatClassLabel, formatDateTime, formatPercent } from "@/lib/utils";
import type { Screening } from "@/types/api";
import { Badge, Card } from "@/components/ui/Primitives";

export default function HistoryPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);

  const params = new URLSearchParams({ page: String(page), page_size: "10" });
  if (search.trim()) params.set("search", search.trim());
  if (category) params.set("predicted_class", category);
  if (statusFilter) params.set("status", statusFilter);

  const { data, isLoading } = useQuery({
    queryKey: ["screenings-history", search, category, statusFilter, page],
    queryFn: () =>
      apiFetch<{ items: Screening[]; total: number; page: number; page_size: number }>(
        `/screenings?${params.toString()}`
      ),
  });

  const handleDelete = async (id: string) => {
    if (!confirm("Permanently delete this screening record?")) return;
    await apiFetch(`/screenings/${id}`, { method: "DELETE" });
    queryClient.invalidateQueries({ queryKey: ["screenings-history"] });
  };

  const items = data?.items || [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / 10));

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
            Screening Archive
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">Screening History</h1>
        </div>
        <div className="flex gap-2">
          <Link
            href="/compare"
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-sm font-medium hover:bg-[var(--bg-primary)]"
          >
            Side-by-Side Compare
          </Link>
          <Link
            href="/screen"
            className="rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white dark:text-[#0B1110]"
          >
            New Screening
          </Link>
        </div>
      </div>

      {/* Filters */}
      <Card className="grid gap-3 p-4 sm:grid-cols-4">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-secondary)]" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search by ID, site, category, or notes..."
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <select
          value={category}
          onChange={(e) => {
            setPage(1);
            setCategory(e.target.value);
          }}
          aria-label="Filter by predicted category"
          className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] px-3 py-2 text-sm"
        >
          <option value="">All Categories</option>
          <option value="acral_lentiginous_melanoma">Acral Lentiginous Melanoma</option>
          <option value="blue_finger">Blue Finger</option>
          <option value="clubbing">Clubbing</option>
          <option value="healthy_nail">Healthy Nail</option>
          <option value="onychogryphosis">Onychogryphosis</option>
          <option value="pitting">Pitting</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          aria-label="Filter by status"
          className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="COMPLETED">Completed</option>
          <option value="FAILED">Failed</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </Card>

      {/* Table */}
      <Card className="overflow-hidden">
        {isLoading ? (
          <div className="h-48 animate-pulse p-6" />
        ) : items.length === 0 ? (
          <div className="p-12 text-center text-sm text-[var(--text-secondary)]">
            {user
              ? "No screening records match your current filters."
              : "Sign in to view saved screening history, or complete a screening in this session."}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--bg-primary)] text-xs text-[var(--text-secondary)]">
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 font-medium">Predicted Category</th>
                  <th className="px-4 py-3 font-medium">Confidence</th>
                  <th className="px-4 py-3 font-medium">Outcome</th>
                  <th className="px-4 py-3 font-medium">Site</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {items.map((s) => (
                  <tr key={s.id} className="hover:bg-[var(--bg-primary)]/50">
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-[var(--text-secondary)]">
                      {formatDateTime(s.created_at)}
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {s.predicted_display_name || formatClassLabel(s.predicted_class)}
                    </td>
                    <td className="tabular-nums px-4 py-3">
                      {formatPercent(s.calibrated_confidence, 1)}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={s.outcome === "UNCERTAIN_PREDICTION" ? "warning" : "accent"}>
                        {(s.outcome || s.status).replace(/_/g, " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-[var(--text-secondary)]">
                      {s.body_site || "—"}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          href={`/screenings/${s.id}`}
                          className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] px-2.5 py-1 text-xs font-medium hover:bg-[var(--bg-primary)]"
                        >
                          <Eye className="h-3.5 w-3.5" />
                          View
                        </Link>
                        {s.status === "COMPLETED" && (
                          <a
                            href={`${API_BASE}/screenings/${s.id}/report`}
                            className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] px-2.5 py-1 text-xs font-medium hover:bg-[var(--bg-primary)]"
                          >
                            <Download className="h-3.5 w-3.5" />
                            PDF
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDelete(s.id)}
                          aria-label="Delete screening"
                          className="rounded-md border border-[var(--border)] p-1 text-[var(--error)] hover:bg-red-500/10"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
          <span>
            Page {page} of {totalPages} ({total} total)
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded-md border border-[var(--border)] px-3 py-1.5 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-md border border-[var(--border)] px-3 py-1.5 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
