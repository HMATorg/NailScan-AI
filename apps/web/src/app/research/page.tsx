"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { API_BASE, apiFetch } from "@/lib/api";
import { formatClassLabel, formatPercent } from "@/lib/utils";
import type { EvaluationData } from "@/types/api";
import { Badge, Card, InfoCallout, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

export default function ResearchPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["models-evaluation"],
    queryFn: () => apiFetch<EvaluationData>("/models/evaluation"),
  });

  const [selectedArch, setSelectedArch] = useState<string>("densenet201");

  if (isLoading || !data) {
    return (
      <div className="mx-auto max-w-7xl space-y-6 px-4 py-12 sm:px-6 lg:px-8">
        <Card className="h-96 animate-pulse" />
      </div>
    );
  }

  const tm = data.internal_test_metrics;
  const history = data.training_histories[selectedArch] || [];
  const cm = data.confusion_matrix;

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <SectionHeader
          eyebrow="Research & Model Evaluation"
          title="Exported training & internal test evaluation"
          description="Every figure below is read directly from the verified nailscan_persistent_v4 evaluation artifacts. Unavailable metrics (such as external clinical validation) are explicitly marked unavailable."
        />
        <Badge variant="accent">Champion: {data.champion_architecture}</Badge>
      </div>

      <ResearchDisclosureBanner />

      {/* Internal Test Metrics Grid */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold">
            Internal Held-Out Test Metrics (n = {data.dataset.splits.test?.total ?? "Unavailable"})
          </h2>
          <Badge variant="warning">Internal Test Only — Not External Clinical Validation</Badge>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Test Accuracy", val: tm ? formatPercent(tm.accuracy, 2) : "Unavailable" },
            { label: "Balanced Accuracy", val: tm ? formatPercent(tm.balanced_accuracy, 2) : "Unavailable" },
            {
              label: "Macro F1 (95% CI)",
              val: tm
                ? `${formatPercent(tm.macro_f1, 2)} [${formatPercent(tm.macro_f1_image_bootstrap_95ci[0], 1)}–${formatPercent(tm.macro_f1_image_bootstrap_95ci[1], 1)}]`
                : "Unavailable",
            },
            { label: "Weighted F1", val: tm ? formatPercent(tm.weighted_f1, 2) : "Unavailable" },
            { label: "Macro OvR ROC-AUC", val: tm ? tm.macro_ovr_roc_auc.toFixed(4) : "Unavailable" },
            { label: "Expected Calibration Error (15 bins)", val: tm ? tm.ece_15_bins.toFixed(4) : "Unavailable" },
            { label: "Multiclass Brier Score", val: tm ? tm.multiclass_brier.toFixed(4) : "Unavailable" },
            {
              label: "External Clinical Validation",
              val: data.external_validation_metrics ? "Available" : "Unavailable",
            },
          ].map((m) => (
            <Card key={m.label} className="p-4">
              <p className="text-xs text-[var(--text-secondary)]">{m.label}</p>
              <p className="mt-1.5 tabular-nums text-lg font-semibold">{m.val}</p>
            </Card>
          ))}
        </div>
      </div>

      {/* Benchmark & Training History Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <h3 className="text-base font-semibold">Validation Architecture Benchmark (Macro F1)</h3>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Champion selected on validation Macro F1 (n = {data.dataset.splits.val?.total}) — never on the test set.
          </p>
          <div className="mt-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.validation_benchmark}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="model" tick={{ fontSize: 12 }} />
                <YAxis domain={[0.92, 1]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="val_macro_f1" name="Val Macro F1" fill="#0F766E" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] text-[var(--text-secondary)]">
                  <th className="py-1.5">Model</th>
                  <th className="py-1.5">Val Macro F1</th>
                  <th className="py-1.5">Parameters</th>
                  <th className="py-1.5">Selection</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {data.validation_benchmark.map((b) => (
                  <tr key={b.model}>
                    <td className="py-1.5 font-mono">{b.model}</td>
                    <td className="tabular-nums py-1.5">{b.val_macro_f1.toFixed(4)}</td>
                    <td className="tabular-nums py-1.5">{b.parameters.toLocaleString()}</td>
                    <td className="py-1.5">
                      {b.is_champion ? <Badge variant="accent">Champion</Badge> : "Candidate"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold">Training & Validation Loss Curves</h3>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                Per-epoch optimization history from exported CSV logs.
              </p>
            </div>
            <div className="flex gap-1">
              {Object.keys(data.training_histories).map((arch) => (
                <button
                  key={arch}
                  type="button"
                  onClick={() => setSelectedArch(arch)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                    selectedArch === arch
                      ? "bg-[var(--accent)] text-white dark:text-[#0B1110]"
                      : "border border-[var(--border)] text-[var(--text-secondary)]"
                  }`}
                >
                  {arch}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-4 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="epoch" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="train_loss" name="Train Loss" stroke="#0F766E" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="val_loss" name="Val Loss" stroke="#B45309" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Per-Class Internal Test Report & Confusion Matrix */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="p-6 lg:col-span-6">
          <h3 className="text-base font-semibold">Per-Class Internal Test Metrics</h3>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] text-[var(--text-secondary)]">
                  <th className="py-2">Class</th>
                  <th className="py-2 text-right">Precision</th>
                  <th className="py-2 text-right">Recall</th>
                  <th className="py-2 text-right">F1</th>
                  <th className="py-2 text-right">Support</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {data.per_class_metrics.map((row) => (
                  <tr key={row.class_label}>
                    <td className="py-2 font-medium">{formatClassLabel(row.class_label)}</td>
                    <td className="tabular-nums py-2 text-right">{formatPercent(row.precision, 1)}</td>
                    <td className="tabular-nums py-2 text-right">{formatPercent(row.recall, 1)}</td>
                    <td className="tabular-nums py-2 text-right font-semibold">{formatPercent(row.f1_score, 1)}</td>
                    <td className="tabular-nums py-2 text-right text-[var(--text-secondary)]">{row.support}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-6 lg:col-span-6">
          <h3 className="text-base font-semibold">Internal Test Confusion Matrix (n = 576)</h3>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Rows = Ground Truth, Columns = Model Prediction (computed from test_predictions.csv).
          </p>
          {cm.matrix && (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full border-collapse text-center text-[11px]">
                <thead>
                  <tr>
                    <th className="p-1.5 text-left text-[var(--text-secondary)]">True \ Pred</th>
                    {cm.labels.map((lbl) => (
                      <th key={lbl} className="p-1.5 font-medium text-[var(--text-secondary)]">
                        {lbl.slice(0, 6)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {cm.matrix.map((row, rIdx) => (
                    <tr key={cm.labels[rIdx]}>
                      <td className="p-1.5 text-left font-medium">{cm.labels[rIdx]}</td>
                      {row.map((val, cIdx) => {
                        const diag = rIdx === cIdx;
                        return (
                          <td
                            key={cIdx}
                            className={`tabular-nums border border-[var(--border)] p-1.5 ${
                              diag
                                ? "bg-[var(--accent-soft)] font-semibold text-[var(--accent)]"
                                : val > 0
                                ? "bg-amber-500/15 text-[var(--warning)]"
                                : "text-[var(--text-secondary)]"
                            }`}
                          >
                            {val}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {/* Exported Visual Artifacts */}
      {data.artifacts_available.gradcam_gallery_png && (
        <Card className="p-6">
          <h3 className="text-base font-semibold">Exported Test-Set Grad-CAM Gallery</h3>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Qualitative Grad-CAM samples exported from the training evaluation pipeline.
          </p>
          <div className="mt-4 overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-primary)]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`${API_BASE}/models/evaluation/artifacts/gradcam_gallery.png`}
              alt="Exported test-set Grad-CAM gallery"
              className="w-full object-contain"
            />
          </div>
        </Card>
      )}

      {/* Dataset & Methodology Disclosures */}
      <InfoCallout title="Mandatory Scientific Disclosures">
        <ul className="mt-1 list-disc space-y-1 pl-4 text-xs">
          {data.disclosures.map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      </InfoCallout>
    </div>
  );
}
