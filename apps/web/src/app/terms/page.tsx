import React from "react";
import { Card, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

export default function TermsPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-8 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="Legal Terms"
        title="Terms of Use"
        description="Conditions governing access to the NailScan-AI research screening platform."
      />
      <ResearchDisclosureBanner />
      <Card className="space-y-6 p-6 sm:p-8 text-sm leading-relaxed text-[var(--text-secondary)]">
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">1. Research & Educational Scope</h3>
          <p className="mt-2">
            NailScan-AI is provided solely for research, educational exploration, and AI explainability
            demonstration. It does not provide medical advice, diagnosis, or treatment recommendations.
          </p>
        </section>
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">2. No Physician-Patient Relationship</h3>
          <p className="mt-2">
            Use of this platform, including review notes recorded by designated research reviewers, does
            not establish a physician-patient relationship. Always consult a qualified healthcare
            professional for medical concerns.
          </p>
        </section>
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">3. Acceptable Use</h3>
          <p className="mt-2">
            Users must submit only photographs they are authorized to share and must not attempt to
            bypass security controls, upload malicious files, or represent research outputs as certified
            clinical diagnoses.
          </p>
        </section>
      </Card>
    </div>
  );
}
