import React from "react";
import { AlertTriangle } from "lucide-react";
import { Card, SectionHeader } from "@/components/ui/Primitives";

const LIMITATIONS = [
  {
    title: "No External Clinical Validation",
    body: "All reported performance metrics were computed on an internal held-out test split (n = 576) from a public dataset. No prospective clinical study or external hospital validation has been conducted.",
  },
  {
    title: "Image-Level Split & Potential Patient Overlap",
    body: "Patient identifiers were unavailable in the source dataset, requiring image-level train/val/test splitting. Multiple images from the same individual may span splits, which can inflate internal metrics.",
  },
  {
    title: "Closed-Set 6-Class Scope",
    body: "The model classifies images strictly among 6 categories. Common conditions such as onychomycosis (fungal nail), paronychia, subungual hematoma, or leukonychia are outside the training taxonomy and will be misassigned.",
  },
  {
    title: "No Validated Nail Presence or OOD Detector",
    body: "Technical image quality checks evaluate sharpness, resolution, lighting, and contrast, but do not verify that a human nail is present. Confidence thresholding alone cannot reliably detect out-of-distribution inputs.",
  },
  {
    title: "Qualitative Grad-CAM Explanations",
    body: "Grad-CAM heatmaps visualize gradient-weighted convolutional activations and are not medically verified lesion localization or segmentation.",
  },
  {
    title: "Unassessed Demographic & Imaging Shifts",
    body: "Performance across diverse skin tones, nail polish, artificial nails, and varying smartphone camera sensors has not been audited.",
  },
];

export default function LimitationsPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-8 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="Responsible AI Disclosure"
        title="Screening Limitations"
        description="Critical scientific, technical, and clinical boundaries of the current NailScan-AI model."
      />
      <div className="grid gap-5 md:grid-cols-2">
        {LIMITATIONS.map((item) => (
          <Card key={item.title} className="p-6">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--warning)]" />
              <div>
                <h3 className="text-base font-semibold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {item.body}
                </p>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
