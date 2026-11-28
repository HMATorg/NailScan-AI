import React from "react";
import Link from "next/link";
import { ArrowRight, Camera, CheckCircle2, Cpu, Eye, FileText, ShieldCheck } from "lucide-react";
import { Card, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

export default function HowItWorksPage() {
  const steps = [
    {
      icon: Camera,
      title: "1. Image Capture or Upload",
      body: "Use a smartphone rear camera or desktop file upload. An on-screen alignment guide helps center the nail plate in even, indirect light without flash glare.",
    },
    {
      icon: CheckCircle2,
      title: "2. Deterministic Quality Assessment",
      body: "Before inference, the Image Quality Assessment engine verifies file integrity, resolution, sharpness (Laplacian variance), brightness, contrast, and EXIF orientation.",
    },
    {
      icon: ShieldCheck,
      title: "3. Consent & Privacy Strip",
      body: "After you confirm consent, EXIF metadata is stripped and the image is stored privately with a randomized object key. Guest screenings remain ephemeral.",
    },
    {
      icon: Cpu,
      title: "4. Calibrated DenseNet-201 Inference",
      body: "The photograph is square-padded with neutral gray (128, 128, 128), bicubic-resized to 224×224, normalized, passed through the trained DenseNet-201 checkpoint, and temperature-scaled.",
    },
    {
      icon: Eye,
      title: "5. Real Grad-CAM Explainability",
      body: "In a separate gradient-enabled pass, Grad-CAM computes spatial attention over DenseNet-201's final convolutional block and unpads it back to your original image coordinates.",
    },
    {
      icon: FileText,
      title: "6. Structured Research Report",
      body: "Review top and alternative calibrated probabilities, inspect the interactive heatmap overlay, and download a structured PDF report to share with a clinician if desired.",
    },
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-10 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="Screening Workflow"
        title="How NailScan-AI works"
        description="Every step from photo capture to visual explanation is deterministic, transparent, and backed by actual model execution."
      />
      <ResearchDisclosureBanner />
      <div className="grid gap-5 md:grid-cols-2">
        {steps.map((s) => (
          <Card key={s.title} className="p-6">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
              <s.icon className="h-5 w-5" />
            </span>
            <h3 className="mt-4 text-base font-semibold">{s.title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">{s.body}</p>
          </Card>
        ))}
      </div>
      <div className="pt-2">
        <Link
          href="/screen"
          className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
        >
          Try the screening workflow
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
