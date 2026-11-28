"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { formatClassLabel, formatDateTime, formatPercent } from "@/lib/utils";
import type { Screening } from "@/types/api";
import { Badge, Card, InfoCallout } from "@/components/ui/Primitives";

export default function ComparePage() {
  const { data } = useQuery({
    queryKey: ["compare-list"],
    queryFn: () => apiFetch<{ items: Screening[] }>("/screenings?page=1&page_size=50&status=COMPLETED"),
  });

  const items = data?.items || [];
  const [leftId, setLeftId] = useState<string>("");
  const [rightId, setRightId] = useState<string>("");

  const left = items.find((i) => i.id === leftId) || items[0] || null;
  const right = items.find((i) => i.id === rightId) || items[1] || null;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
          Historical Comparison
        </p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">
          Side-by-Side Screening Comparison
        </h1>
      </div>

      <InfoCallout title="Non-Clinical Comparison Notice">
        Visual differences or changes in calibrated model probabilities between two photographs reflect
        image appearance and lighting differences and must not be interpreted as clinically established
        disease progression or improvement.
      </InfoCallout>

      {items.length < 2 ? (
        <Card className="p-10 text-center text-sm text-[var(--text-secondary)]">
          Complete at least two screenings to compare photographs and model outputs side by side.
        </Card>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)]">
                Baseline Screening
              </label>
              <select
                value={left?.id || ""}
                onChange={(e) => setLeftId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
              >
                {items.map((s) => (
                  <option key={s.id} value={s.id}>
                    {formatDateTime(s.created_at)} — {formatClassLabel(s.predicted_class)} (
                    {formatPercent(s.calibrated_confidence, 1)})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)]">
                Follow-Up Screening
              </label>
              <select
                value={right?.id || ""}
                onChange={(e) => setRightId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
              >
                {items.map((s) => (
                  <option key={s.id} value={s.id}>
                    {formatDateTime(s.created_at)} — {formatClassLabel(s.predicted_class)} (
                    {formatPercent(s.calibrated_confidence, 1)})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            {[left, right].map(
              (s, idx) =>
                s && (
                  <Card key={`${s.id}-${idx}`} className="space-y-4 p-5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">
                        {formatDateTime(s.created_at)}
                      </span>
                      <Badge variant={s.outcome === "UNCERTAIN_PREDICTION" ? "warning" : "accent"}>
                        {(s.outcome || s.status).replace(/_/g, " ")}
                      </Badge>
                    </div>
                    {s.image_url && (
                      <div className="flex aspect-[4/3] items-center justify-center overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-primary)]">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={s.image_url} alt="Screening photograph" className="max-h-full max-w-full object-contain" />
                      </div>
                    )}
                    <div>
                      <h3 className="text-lg font-semibold">
                        {s.predicted_display_name || formatClassLabel(s.predicted_class)}
                      </h3>
                      <p className="tabular-nums text-sm text-[var(--accent)]">
                        Calibrated confidence: {formatPercent(s.calibrated_confidence, 1)}
                      </p>
                      <p className="mt-1 text-xs text-[var(--text-secondary)]">
                        Model: {s.model.version} • Site: {s.body_site || "Unspecified"}
                      </p>
                    </div>
                  </Card>
                )
            )}
          </div>
        </>
      )}
    </div>
  );
}
