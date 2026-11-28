"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, Stethoscope } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { formatClassLabel, formatDateTime, formatPercent } from "@/lib/utils";
import { Badge, Card, InfoCallout } from "@/components/ui/Primitives";

interface SharedScreening {
  id: string;
  created_at: string;
  outcome: string;
  predicted_class: string;
  calibrated_confidence: number;
  image_quality_status: string;
  body_site: string | null;
  review_status: string;
  agreement: string | null;
  review_notes: string | null;
  reviewed_at: string | null;
}

export default function ReviewerPage() {
  const { user, hasRole } = useAuth();
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [agreement, setAgreement] = useState<"AGREE" | "DISAGREE" | "UNCERTAIN">("AGREE");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const authorized = hasRole("reviewer") || hasRole("admin");

  const { data, isLoading } = useQuery({
    queryKey: ["reviewer-screenings"],
    queryFn: () =>
      apiFetch<{ reviewer_notice: string; items: SharedScreening[] }>("/reviewer/screenings"),
    enabled: authorized,
  });

  if (!user || !authorized) {
    return (
      <div className="mx-auto max-w-lg px-4 py-16 text-center">
        <h1 className="text-xl font-semibold">Clinical Reviewer Access Required</h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Sign in with an authorized reviewer account to inspect explicitly shared screenings.
        </p>
      </div>
    );
  }

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    setSaving(true);
    try {
      await apiFetch(`/reviewer/screenings/${selectedId}/review`, {
        method: "POST",
        body: JSON.stringify({ agreement, review_notes: notes }),
      });
      setSelectedId(null);
      setNotes("");
      queryClient.invalidateQueries({ queryKey: ["reviewer-screenings"] });
    } finally {
      setSaving(false);
    }
  };

  const items = data?.items || [];

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
          <Stethoscope className="h-5 w-5" />
        </span>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Clinical Reviewer Workspace</h1>
          <p className="text-xs text-[var(--text-secondary)]">
            Showing only screenings explicitly shared for review by participants.
          </p>
        </div>
      </div>

      {data?.reviewer_notice && (
        <InfoCallout title="Credential Scope Notice">{data.reviewer_notice}</InfoCallout>
      )}

      {isLoading ? (
        <Card className="h-48 animate-pulse" />
      ) : items.length === 0 ? (
        <Card className="p-10 text-center text-sm text-[var(--text-secondary)]">
          No screenings have been explicitly shared for review yet. Participants can toggle
          &ldquo;Share for Review&rdquo; on any completed screening result.
        </Card>
      ) : (
        <div className="grid gap-4">
          {items.map((item) => (
            <Card key={item.id} className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-semibold">
                      {formatClassLabel(item.predicted_class)}
                    </h3>
                    <Badge variant={item.review_status === "REVIEWED" ? "success" : "warning"}>
                      {item.review_status}
                    </Badge>
                    {item.agreement && <Badge variant="accent">{item.agreement}</Badge>}
                  </div>
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    {formatDateTime(item.created_at)} • Confidence:{" "}
                    <span className="tabular-nums font-medium">
                      {formatPercent(item.calibrated_confidence, 1)}
                    </span>{" "}
                    • Quality: {item.image_quality_status}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Link
                    href={`/screenings/${item.id}`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-primary)]"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Inspect Image & Grad-CAM
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedId(item.id);
                      setAgreement((item.agreement as "AGREE" | "DISAGREE" | "UNCERTAIN") || "AGREE");
                      setNotes(item.review_notes || "");
                    }}
                    className="rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-white dark:text-[#0B1110]"
                  >
                    {item.review_status === "REVIEWED" ? "Update Review" : "Record Review"}
                  </button>
                </div>
              </div>
              {item.review_notes && (
                <p className="mt-3 rounded-lg bg-[var(--bg-primary)] p-3 text-xs text-[var(--text-secondary)]">
                  <strong className="text-[var(--text-primary)]">Notes: </strong>
                  {item.review_notes}
                </p>
              )}

              {selectedId === item.id && (
                <form
                  onSubmit={handleSubmitReview}
                  className="mt-4 space-y-3 border-t border-[var(--border)] pt-4"
                >
                  <div className="flex flex-wrap gap-2">
                    {(["AGREE", "DISAGREE", "UNCERTAIN"] as const).map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => setAgreement(opt)}
                        className={`rounded-md border px-3 py-1 text-xs font-medium ${
                          agreement === opt
                            ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]"
                            : "border-[var(--border)]"
                        }`}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                  <textarea
                    required
                    minLength={3}
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Record visual observations, image quality comments, and agreement rationale..."
                    className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-3 text-sm"
                  />
                  <div className="flex gap-2">
                    <button
                      type="submit"
                      disabled={saving}
                      className="rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-medium text-white dark:text-[#0B1110]"
                    >
                      {saving ? "Saving..." : "Submit Review"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setSelectedId(null)}
                      className="rounded-lg border border-[var(--border)] px-4 py-2 text-xs font-medium"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
