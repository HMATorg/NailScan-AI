import React from "react";
import { Card, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

const FAQS = [
  {
    q: "Is NailScan-AI a medical diagnosis tool?",
    a: "No. NailScan-AI is a research prototype for explainable nail condition screening. Its outputs have not been clinically validated and must never be used as a substitute for evaluation by a qualified healthcare professional or dermatologist.",
  },
  {
    q: "What conditions can the model recognize?",
    a: "The active DenseNet-201 model was trained on 6 categories: Acral Lentiginous Melanoma, Blue Finger, Clubbing, Healthy Nail, Onychogryphosis, and Pitting. Conditions outside these 6 categories are not recognized.",
  },
  {
    q: "What does a 'Healthy Nail' result mean?",
    a: "It indicates that the photograph visually resembles the Healthy Nail category in the training dataset. It does not rule out dermatological, fungal, or systemic medical conditions.",
  },
  {
    q: "What happens when the AI returns an Uncertain Prediction?",
    a: "When the calibrated top probability falls below the configured abstention threshold, NailScan-AI explicitly abstains rather than forcing a confident label. Retake the photograph in clearer lighting or consult a healthcare professional.",
  },
  {
    q: "What does the Grad-CAM heatmap show?",
    a: "Grad-CAM highlights image regions that most strongly influenced the neural network's prediction score. It is a qualitative interpretability tool and does not prove clinical lesion localization.",
  },
  {
    q: "How are my nail photographs stored and protected?",
    a: "EXIF metadata (including GPS coordinates and camera identifiers) is stripped on upload. Images are stored privately with randomized keys, never sent to third-party AI APIs, and can be deleted by you at any time. Guest screenings are ephemeral by default.",
  },
  {
    q: "Why does the model report ~98.4% internal test accuracy?",
    a: "That figure is measured strictly on an internal held-out test split (n=576) from the source dataset. Because patient identifiers were unavailable, image-level splitting was used and patient overlap cannot be ruled out. Real-world clinical accuracy has not been measured.",
  },
];

export default function FaqPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-8 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="Frequently Asked Questions"
        title="Answers about NailScan-AI"
        description="Key clinical boundaries, technical methodology, and privacy practices."
      />
      <ResearchDisclosureBanner />
      <div className="space-y-4">
        {FAQS.map((item) => (
          <Card key={item.q} className="p-6">
            <h3 className="text-base font-semibold text-[var(--text-primary)]">{item.q}</h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">{item.a}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
