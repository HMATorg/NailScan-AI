"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  Eye,
  FileText,
  Lock,
  ScanLine,
  Shield,
  Sliders,
  Sparkles,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatPercent } from "@/lib/utils";
import type { ClassEducation, EvaluationData } from "@/types/api";
import { Badge, Card, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

export default function LandingPage() {
  const { data: evalData } = useQuery({
    queryKey: ["models-evaluation"],
    queryFn: () => apiFetch<EvaluationData>("/models/evaluation"),
  });

  const { data: classData } = useQuery({
    queryKey: ["models-classes"],
    queryFn: () => apiFetch<{ num_classes: number; classes: ClassEducation[] }>("/models/classes"),
  });

  const testMetrics = evalData?.internal_test_metrics;
  const classes = classData?.classes || [];

  return (
    <div className="flex flex-col">
      {/* Hero Section */}
      <section className="relative border-b border-[var(--border)] bg-[var(--surface)]">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="space-y-6 lg:col-span-6">
              <Badge variant="accent">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Explainable Deep Learning Research Platform
              </Badge>

              <h1 className="text-4xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-5xl lg:leading-[1.12]">
                Intelligent, explainable nail condition screening.
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-[var(--text-secondary)] sm:text-lg">
                Capture or upload a nail photograph for deterministic quality assessment, calibrated
                DenseNet-201 probability estimation, interactive Grad-CAM visual explanations, and
                structured screening reports.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  href="/screen"
                  className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-3 text-sm font-medium text-white transition-colors hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
                >
                  Start a screening
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  href="/technology"
                  className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-5 py-3 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-primary)]"
                >
                  Explore the technology
                </Link>
              </div>

              <ResearchDisclosureBanner compact className="mt-4" />
            </div>

            {/* Product Preview Card */}
            <div className="lg:col-span-6">
              <Card className="overflow-hidden p-6">
                <div className="flex items-center justify-between border-b border-[var(--border)] pb-4">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
                      <ScanLine className="h-4 w-4" />
                    </span>
                    <div>
                      <p className="text-sm font-semibold">Real-Time Screening Pipeline</p>
                      <p className="text-xs text-[var(--text-secondary)]">
                        {evalData?.model_version || "DenseNet-201"} • Temperature-Calibrated
                      </p>
                    </div>
                  </div>
                  <Badge variant="neutral">Research Output</Badge>
                </div>

                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                    <p className="text-xs font-medium text-[var(--text-secondary)]">
                      1. Quality & Preprocessing
                    </p>
                    <ul className="mt-3 space-y-2 text-xs text-[var(--text-primary)]">
                      <li className="flex items-center gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accent)]" />
                        Blur, exposure & contrast checks
                      </li>
                      <li className="flex items-center gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accent)]" />
                        EXIF orientation & metadata strip
                      </li>
                      <li className="flex items-center gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accent)]" />
                        Square-pad 224×224 bicubic tensor
                      </li>
                    </ul>
                  </div>

                  <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                    <p className="text-xs font-medium text-[var(--text-secondary)]">
                      2. Calibrated Explainable Output
                    </p>
                    <ul className="mt-3 space-y-2 text-xs text-[var(--text-primary)]">
                      <li className="flex items-center gap-2">
                        <Eye className="h-3.5 w-3.5 text-[var(--accent)]" />
                        Real Grad-CAM spatial overlay
                      </li>
                      <li className="flex items-center gap-2">
                        <Sliders className="h-3.5 w-3.5 text-[var(--accent)]" />
                        Temperature scaling (T = {evalData?.calibration.temperature.toFixed(2) || "1.69"})
                      </li>
                      <li className="flex items-center gap-2">
                        <FileText className="h-3.5 w-3.5 text-[var(--accent)]" />
                        Structured PDF research report
                      </li>
                    </ul>
                  </div>
                </div>

                <div className="mt-5 grid grid-cols-3 gap-3 border-t border-[var(--border)] pt-4 text-center">
                  <div>
                    <p className="tabular-nums text-lg font-semibold text-[var(--text-primary)]">
                      {classes.length || 6}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)]">Trained Classes</p>
                  </div>
                  <div>
                    <p className="tabular-nums text-lg font-semibold text-[var(--text-primary)]">
                      {testMetrics ? formatPercent(testMetrics.macro_f1, 1) : "—"}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)]">Internal Test F1*</p>
                  </div>
                  <div>
                    <p className="tabular-nums text-lg font-semibold text-[var(--text-primary)]">
                      {testMetrics ? testMetrics.ece_15_bins.toFixed(3) : "—"}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)]">Calibration ECE*</p>
                  </div>
                </div>
                <p className="mt-3 text-[11px] text-[var(--text-secondary)]">
                  *Measured on internal held-out test split (n = {evalData?.dataset.splits.test?.total || 576}); not externally validated clinical accuracy.
                </p>
              </Card>
            </div>
          </div>
        </div>
      </section>

      {/* Three-Step Screening Process */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <SectionHeader
          eyebrow="Workflow"
          title="Three-step explainable screening"
          description="Built for real-world smartphones, tablets, and desktops with local preview feedback and transparent server-driven processing."
        />
        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {[
            {
              step: "01",
              icon: Camera,
              title: "Capture or upload",
              desc: "Use your device camera with an alignment guide or drag-and-drop a photograph. Local checks flag blur or lighting issues before submission.",
            },
            {
              step: "02",
              icon: ScanLine,
              title: "Calibrated CNN inference",
              desc: "The champion DenseNet-201 model runs exact letterboxed preprocessing, temperature scaling, and abstention thresholding with live status streaming.",
            },
            {
              step: "03",
              icon: Eye,
              title: "Grad-CAM & PDF report",
              desc: "Inspect interactive Grad-CAM heatmaps with opacity and comparison controls, review alternative probabilities, and export a structured PDF report.",
            },
          ].map((item) => (
            <Card key={item.step} className="p-6">
              <div className="flex items-center justify-between">
                <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
                  <item.icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="tabular-nums text-xs font-semibold text-[var(--text-secondary)]">
                  STEP {item.step}
                </span>
              </div>
              <h3 className="mt-5 text-lg font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                {item.desc}
              </p>
            </Card>
          ))}
        </div>
      </section>

      {/* Supported Categories from actual model */}
      <section className="border-y border-[var(--border)] bg-[var(--surface)]">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <SectionHeader
              eyebrow="Model Scope"
              title="Supported screening categories"
              description="Directly derived from the trained model class mapping. Conditions outside these 6 categories are not recognized."
            />
            <Link
              href="/conditions"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-[var(--accent)] hover:underline"
            >
              View full condition reference
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {classes.map((cls) => (
              <Card key={cls.class_label} className="p-5">
                <p className="text-xs font-medium text-[var(--accent)]">{cls.category_type}</p>
                <h3 className="mt-1.5 text-base font-semibold">{cls.display_name}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {cls.summary}
                </p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Research Performance & Privacy */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid gap-8 lg:grid-cols-2">
          <Card className="p-6 sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
              Internal Dataset Evaluation
            </p>
            <h3 className="mt-2 text-xl font-semibold">Transparent research metrics</h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              All metrics are loaded directly from exported training evaluation artifacts on the
              internal held-out test split (n = {evalData?.dataset.splits.test?.total || 576}).
              External clinical validation has not yet been performed.
            </p>
            <div className="mt-6 grid grid-cols-2 gap-4">
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                <p className="text-xs text-[var(--text-secondary)]">Internal Test Accuracy</p>
                <p className="mt-1 tabular-nums text-2xl font-semibold">
                  {testMetrics ? formatPercent(testMetrics.accuracy, 2) : "—"}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                <p className="text-xs text-[var(--text-secondary)]">Macro OvR ROC-AUC</p>
                <p className="mt-1 tabular-nums text-2xl font-semibold">
                  {testMetrics ? testMetrics.macro_ovr_roc_auc.toFixed(4) : "—"}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                <p className="text-xs text-[var(--text-secondary)]">Balanced Accuracy</p>
                <p className="mt-1 tabular-nums text-2xl font-semibold">
                  {testMetrics ? formatPercent(testMetrics.balanced_accuracy, 2) : "—"}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                <p className="text-xs text-[var(--text-secondary)]">Multiclass Brier Score</p>
                <p className="mt-1 tabular-nums text-2xl font-semibold">
                  {testMetrics ? testMetrics.multiclass_brier.toFixed(4) : "—"}
                </p>
              </div>
            </div>
            <Link
              href="/research"
              className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-[var(--accent)] hover:underline"
            >
              Inspect full evaluation dashboard
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Card>

          <Card className="p-6 sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
              Privacy & Security
            </p>
            <h3 className="mt-2 text-xl font-semibold">Designed for sensitive visual data</h3>
            <ul className="mt-5 space-y-4 text-sm text-[var(--text-secondary)]">
              <li className="flex items-start gap-3">
                <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
                <span>
                  <strong className="text-[var(--text-primary)]">EXIF metadata removal:</strong>{" "}
                  Uploaded photographs are re-encoded without camera GPS or device EXIF tags.
                </span>
              </li>
              <li className="flex items-start gap-3">
                <Shield className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
                <span>
                  <strong className="text-[var(--text-primary)]">Ownership-enforced storage:</strong>{" "}
                  Images and PDF reports are stored privately with randomized keys and never shared
                  with third-party AI APIs or analytics trackers.
                </span>
              </li>
              <li className="flex items-start gap-3">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
                <span>
                  <strong className="text-[var(--text-primary)]">User-controlled deletion:</strong>{" "}
                  Guest screenings are ephemeral by default, and registered users can permanently
                  delete any screening at any time.
                </span>
              </li>
            </ul>
            <Link
              href="/privacy"
              className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-[var(--accent)] hover:underline"
            >
              Read privacy & retention policy
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Card>
        </div>
      </section>

      {/* Final CTA */}
      <section className="border-t border-[var(--border)] bg-[var(--surface)]">
        <div className="mx-auto max-w-7xl px-4 py-14 text-center sm:px-6 lg:px-8">
          <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Ready to try explainable nail screening?
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-sm text-[var(--text-secondary)] sm:text-base">
            Capture or upload a clear photograph of a single nail in even lighting to receive
            calibrated research predictions and Grad-CAM visual explanations.
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <Link
              href="/screen"
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-6 py-3 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
            >
              Start a screening
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/faq"
              className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] px-6 py-3 text-sm font-medium hover:bg-[var(--bg-primary)]"
            >
              Read FAQ
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
