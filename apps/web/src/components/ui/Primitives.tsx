import React from "react";
import { AlertTriangle, Info } from "lucide-react";
import { cn } from "@/lib/utils";

export function Card({
  className,
  children,
}: {
  className?: string;
  children?: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border border-[var(--border)] bg-[var(--surface)] shadow-[0_1px_2px_rgba(15,23,42,0.04)]",
        className
      )}
    >
      {children}
    </div>
  );
}

export function Badge({
  variant = "neutral",
  className,
  children,
}: {
  variant?: "neutral" | "accent" | "success" | "warning" | "error";
  className?: string;
  children: React.ReactNode;
}) {
  const styles = {
    neutral: "border-[var(--border)] bg-[var(--bg-primary)] text-[var(--text-secondary)]",
    accent: "border-[var(--accent)]/25 bg-[var(--accent-soft)] text-[var(--accent)]",
    success: "border-emerald-600/25 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300",
    warning: "border-amber-600/25 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300",
    error: "border-red-600/25 bg-red-50 text-red-800 dark:bg-red-950/40 dark:text-red-300",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border px-2.5 py-0.5 text-xs font-medium",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function ResearchDisclosureBanner({
  compact = false,
  className,
}: {
  compact?: boolean;
  className?: string;
}) {
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-3 rounded-xl border border-amber-500/30 bg-amber-50/70 px-4 py-3 text-amber-950 dark:bg-amber-950/25 dark:text-amber-200",
        className
      )}
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" aria-hidden="true" />
      <p className={cn("leading-relaxed", compact ? "text-xs" : "text-sm")}>
        <strong className="font-semibold">Research Use Only — Not a Clinical Diagnosis.</strong>{" "}
        NailScan-AI provides AI-assisted visual screening research outputs and qualitative Grad-CAM
        explanations. It is not clinically validated and cannot replace evaluation by a qualified
        healthcare professional or dermatologist.
      </p>
    </div>
  );
}

export function SectionHeader({
  eyebrow,
  title,
  description,
  className,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  className?: string;
}) {
  return (
    <div className={cn("max-w-2xl", className)}>
      {eyebrow && (
        <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
          {eyebrow}
        </p>
      )}
      <h2 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-3xl">
        {title}
      </h2>
      {description && (
        <p className="mt-3 text-base leading-relaxed text-[var(--text-secondary)]">{description}</p>
      )}
    </div>
  );
}

export function InfoCallout({
  title,
  children,
  className,
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg-primary)] p-4",
        className
      )}
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
      <div className="space-y-1 text-sm">
        <p className="font-medium text-[var(--text-primary)]">{title}</p>
        <div className="text-[var(--text-secondary)]">{children}</div>
      </div>
    </div>
  );
}
