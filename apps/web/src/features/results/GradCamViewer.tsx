"use client";

import React, { useState } from "react";
import { Eye, RotateCcw, Sliders } from "lucide-react";
import type { ExplanationResult } from "@/types/api";
import { Badge, Card } from "@/components/ui/Primitives";

type ViewMode = "overlay" | "slider" | "side-by-side" | "heatmap" | "original";

export function GradCamViewer({
  originalUrl,
  explanation,
}: {
  originalUrl: string | null;
  explanation: ExplanationResult | null;
}) {
  const [viewMode, setViewMode] = useState<ViewMode>("overlay");
  const [opacity, setOpacity] = useState(55);
  const [splitPos, setSplitPos] = useState(50);

  const resetControls = () => {
    setViewMode("overlay");
    setOpacity(55);
    setSplitPos(50);
  };

  if (!originalUrl) {
    return (
      <Card className="p-6 text-center text-sm text-[var(--text-secondary)]">
        Original image unavailable.
      </Card>
    );
  }

  const hasCam = Boolean(
    explanation && explanation.status === "COMPLETED" && explanation.heatmap_url
  );

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] px-5 py-4">
        <div className="flex items-center gap-2">
          <Eye className="h-4 w-4 text-[var(--accent)]" />
          <h3 className="text-sm font-semibold">Grad-CAM Visual Explanation</h3>
          {explanation?.target_layer && (
            <Badge variant="neutral">Layer: {explanation.target_layer}</Badge>
          )}
        </div>

        {hasCam && (
          <div className="flex flex-wrap items-center gap-1">
            {(
              [
                ["overlay", "Overlay"],
                ["slider", "Compare Slider"],
                ["side-by-side", "Side-by-Side"],
                ["heatmap", "Heatmap"],
                ["original", "Original"],
              ] as [ViewMode, string][]
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setViewMode(key)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  viewMode === key
                    ? "bg-[var(--accent)] text-white dark:text-[#0B1110]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-primary)]"
                }`}
              >
                {label}
              </button>
            ))}
            <button
              type="button"
              onClick={resetControls}
              title="Reset visualization controls"
              aria-label="Reset visualization controls"
              className="ml-1 rounded-md border border-[var(--border)] p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>

      <div className="p-5">
        {!hasCam ? (
          <div className="space-y-4">
            <div className="flex aspect-[4/3] items-center justify-center overflow-hidden rounded-xl bg-[var(--bg-primary)]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={originalUrl} alt="Submitted nail photograph" className="max-h-full max-w-full object-contain" />
            </div>
            <p className="text-xs text-[var(--warning)]">
              {explanation?.error_message ||
                "Grad-CAM visual explanation is currently unavailable for this screening. The classification result remains valid."}
            </p>
          </div>
        ) : viewMode === "side-by-side" ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <figure className="space-y-1.5">
              <div className="flex aspect-[4/3] items-center justify-center overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-primary)]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={originalUrl} alt="Original nail photograph" className="max-h-full max-w-full object-contain" />
              </div>
              <figcaption className="text-center text-xs text-[var(--text-secondary)]">Original Photograph</figcaption>
            </figure>
            <figure className="space-y-1.5">
              <div className="relative flex aspect-[4/3] items-center justify-center overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-primary)]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={originalUrl} alt="Original base" className="max-h-full max-w-full object-contain" />
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={explanation!.heatmap_url!}
                  alt="Grad-CAM attention overlay"
                  style={{ opacity: opacity / 100 }}
                  className="pointer-events-none absolute inset-0 m-auto max-h-full max-w-full object-contain"
                />
              </div>
              <figcaption className="text-center text-xs text-[var(--text-secondary)]">Grad-CAM Overlay ({opacity}%)</figcaption>
            </figure>
          </div>
        ) : viewMode === "slider" ? (
          <div className="space-y-3">
            <div className="relative mx-auto aspect-[4/3] max-h-[420px] overflow-hidden rounded-xl border border-[var(--border)] bg-black/5">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={originalUrl}
                alt="Original photograph"
                className="h-full w-full object-contain"
              />
              <div
                style={{ clipPath: `inset(0 ${100 - splitPos}% 0 0)` }}
                className="pointer-events-none absolute inset-0"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={explanation!.overlay_url || explanation!.heatmap_url!}
                  alt="Grad-CAM overlay comparison"
                  className="h-full w-full object-contain"
                />
              </div>
              <div
                style={{ left: `${splitPos}%` }}
                className="pointer-events-none absolute inset-y-0 w-0.5 bg-white shadow"
              />
            </div>
            <label className="flex items-center gap-3 text-xs text-[var(--text-secondary)]">
              <span>Before / After split</span>
              <input
                type="range"
                min={0}
                max={100}
                value={splitPos}
                onChange={(e) => setSplitPos(Number(e.target.value))}
                className="flex-1 accent-[var(--accent)]"
              />
              <span className="tabular-nums w-9 text-right">{splitPos}%</span>
            </label>
          </div>
        ) : (
          <div className="relative mx-auto flex aspect-[4/3] max-h-[420px] items-center justify-center overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-primary)]">
            {viewMode !== "heatmap" && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={originalUrl}
                alt="Original nail photograph"
                className="max-h-full max-w-full object-contain"
              />
            )}
            {(viewMode === "overlay" || viewMode === "heatmap") && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={explanation!.heatmap_url!}
                alt="Grad-CAM activation heatmap"
                style={{ opacity: viewMode === "heatmap" ? 1 : opacity / 100 }}
                className={`${
                  viewMode === "overlay" ? "pointer-events-none absolute inset-0 m-auto" : ""
                } max-h-full max-w-full object-contain`}
              />
            )}
          </div>
        )}

        {/* Opacity & Color Legend */}
        {hasCam && (
          <div className="mt-4 space-y-3 border-t border-[var(--border)] pt-4">
            {(viewMode === "overlay" || viewMode === "side-by-side") && (
              <label className="flex items-center gap-3 text-xs text-[var(--text-secondary)]">
                <Sliders className="h-3.5 w-3.5 text-[var(--accent)]" />
                <span>Heatmap opacity</span>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={opacity}
                  onChange={(e) => setOpacity(Number(e.target.value))}
                  className="flex-1 accent-[var(--accent)]"
                />
                <span className="tabular-nums w-9 text-right">{opacity}%</span>
              </label>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--text-secondary)]">
              <span>Attention Influence Scale (Turbo Colormap):</span>
              <div className="flex items-center gap-2">
                <span>Low</span>
                <div
                  aria-label="Color legend from low influence blue to high influence red"
                  className="h-2.5 w-36 rounded-full"
                  style={{
                    background:
                      "linear-gradient(90deg, #30123b 0%, #4662d7 25%, #35abf8 45%, #a2fc3c 68%, #fb8022 85%, #7a0403 100%)",
                  }}
                />
                <span>High</span>
              </div>
            </div>

            <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
              {explanation!.disclaimer}
            </p>
          </div>
        )}
      </div>
    </Card>
  );
}
