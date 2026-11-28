import React from "react";
import { Card, SectionHeader } from "@/components/ui/Primitives";

export default function PrivacyPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-8 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="Privacy & Data Protection"
        title="Privacy Policy"
        description="How NailScan-AI handles nail photographs, screening records, consent, and user-controlled deletion."
      />
      <Card className="space-y-6 p-6 sm:p-8 text-sm leading-relaxed text-[var(--text-secondary)]">
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">1. Sensitive Visual Data Handling</h3>
          <p className="mt-2">
            Nail photographs and screening results are treated as sensitive personal health-related data.
            Uploaded images are never transmitted to external third-party AI APIs, advertising networks,
            or analytics providers.
          </p>
        </section>
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">2. EXIF Metadata Stripping & Private Storage</h3>
          <p className="mt-2">
            All uploaded photographs are decoded, orientation-corrected, and re-encoded without EXIF
            metadata (removing GPS coordinates, device serial numbers, and timestamps). Stored copies
            use randomized UUID keys in private storage accessible only via authenticated ownership checks.
          </p>
        </section>
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">3. Ephemeral Guest Screenings</h3>
          <p className="mt-2">
            Guest screenings are marked ephemeral by default and subject to short-lived retention expiry.
            Registered users explicitly control whether screenings are saved to personal history and may
            permanently delete any screening record (along with its images, Grad-CAM maps, and PDF reports)
            at any time.
          </p>
        </section>
        <section>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">4. Regulatory Notice</h3>
          <p className="mt-2">
            While technical safeguards (Argon2id hashing, HttpOnly cookies, RBAC, audit logging, and
            consent tracking) are implemented, deployment in a clinical or commercial jurisdiction
            requires independent legal review for HIPAA, GDPR, or local healthcare privacy compliance.
          </p>
        </section>
      </Card>
    </div>
  );
}
