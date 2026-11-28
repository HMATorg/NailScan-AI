import React from "react";
import Link from "next/link";
import { ScanLine } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-[var(--border)] bg-[var(--surface)]">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-8 md:grid-cols-4">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent)] text-white dark:text-[#0B1110]">
                <ScanLine className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="font-semibold tracking-tight">NailScan-AI</span>
            </div>
            <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
              Explainable intelligent nail disease screening research platform powered by calibrated
              DenseNet-201 inference and Grad-CAM visual explanations.
            </p>
            <p className="text-xs font-medium text-[var(--warning)]">
              Research prototype only — not a clinical diagnostic medical device.
            </p>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Platform
            </h3>
            <ul className="space-y-2 text-sm text-[var(--text-secondary)]">
              <li><Link href="/screen" className="hover:text-[var(--text-primary)]">Start a Screening</Link></li>
              <li><Link href="/how-it-works" className="hover:text-[var(--text-primary)]">How It Works</Link></li>
              <li><Link href="/technology" className="hover:text-[var(--text-primary)]">Explainable AI</Link></li>
              <li><Link href="/conditions" className="hover:text-[var(--text-primary)]">Supported Conditions</Link></li>
            </ul>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Research
            </h3>
            <ul className="space-y-2 text-sm text-[var(--text-secondary)]">
              <li><Link href="/research" className="hover:text-[var(--text-primary)]">Evaluation Dashboard</Link></li>
              <li><Link href="/limitations" className="hover:text-[var(--text-primary)]">Screening Limitations</Link></li>
              <li><Link href="/faq" className="hover:text-[var(--text-primary)]">Frequently Asked Questions</Link></li>
            </ul>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Governance & Legal
            </h3>
            <ul className="space-y-2 text-sm text-[var(--text-secondary)]">
              <li><Link href="/privacy" className="hover:text-[var(--text-primary)]">Privacy Policy</Link></li>
              <li><Link href="/terms" className="hover:text-[var(--text-primary)]">Terms of Use</Link></li>
              <li><Link href="/limitations" className="hover:text-[var(--text-primary)]">Research Disclosure</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-10 border-t border-[var(--border)] pt-6 text-xs text-[var(--text-secondary)] sm:flex sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} NailScan-AI Research Platform. All rights reserved.</p>
          <p className="mt-2 sm:mt-0">
            Internal dataset metrics do not represent externally validated clinical accuracy.
          </p>
        </div>
      </div>
    </footer>
  );
}
