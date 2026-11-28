import React from "react";
import Link from "next/link";
import { ArrowRight, Cpu, Eye, Gauge, Layers } from "lucide-react";
import { Card, InfoCallout, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

export default function TechnologyPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-10 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="AI Architecture & Explainability"
        title="Calibrated deep learning with real Grad-CAM"
        description="Built around the actual trained DenseNet-201 champion checkpoint selected by validation Macro F1 across three candidate CNN architectures."
      />
      <ResearchDisclosureBanner />

      <div className="grid gap-6 md:grid-cols-2">
        <Card className="p-6">
          <Layers className="h-5 w-5 text-[var(--accent)]" />
          <h3 className="mt-3 text-base font-semibold">Aspect-Ratio Preserving Preprocessing</h3>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            Rather than distorting nail geometry with direct stretching, NailScan-AI applies exact
            EXIF transposition, RGB conversion, centered neutral-gray letterbox padding
            (<code>128, 128, 128</code>), bicubic 224×224 resizing, and ImageNet normalization.
          </p>
        </Card>

        <Card className="p-6">
          <Gauge className="h-5 w-5 text-[var(--accent)]" />
          <h3 className="mt-3 text-base font-semibold">Temperature Scaling & Abstention</h3>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            Raw logits are divided by the fitted validation temperature (T = 1.6902) prior to
            softmax, reducing overconfidence (internal test ECE = 0.0110). Predictions below the
            exploratory confidence threshold trigger an explicit uncertain outcome.
          </p>
        </Card>

        <Card className="p-6">
          <Eye className="h-5 w-5 text-[var(--accent)]" />
          <h3 className="mt-3 text-base font-semibold">Unpadded Grad-CAM Alignment</h3>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            Grad-CAM runs in a dedicated gradient-enabled pass over <code>features.norm5</code> of
            DenseNet-201. The resulting activation map is mathematically unpadded to reverse
            letterboxing and align accurately with your original photograph.
          </p>
        </Card>

        <Card className="p-6">
          <Cpu className="h-5 w-5 text-[var(--accent)]" />
          <h3 className="mt-3 text-base font-semibold">Safe, Reproducible Runtime</h3>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            Model weights are SHA-256 verified, loaded strictly with <code>weights_only=True</code>{" "}
            from trusted read-only artifact storage, warmed up once at startup, and bounded with
            concurrency controls for predictable latency.
          </p>
        </Card>
      </div>

      <InfoCallout title="Important Interpretability Caveat">
        Grad-CAM heatmaps show which pixels most strongly influenced the neural network&apos;s
        prediction score. They are qualitative research tools and do not represent medically
        confirmed lesion boundaries or diagnostic localization.
      </InfoCallout>

      <div className="flex flex-wrap gap-3">
        <Link
          href="/research"
          className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
        >
          Inspect Research Evaluation Dashboard
          <ArrowRight className="h-4 w-4" />
        </Link>
        <Link
          href="/limitations"
          className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] px-5 py-2.5 text-sm font-medium hover:bg-[var(--bg-primary)]"
        >
          Read Screening Limitations
        </Link>
      </div>
    </div>
  );
}
