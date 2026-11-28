"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import type { ClassEducation } from "@/types/api";
import { Badge, Card, ResearchDisclosureBanner, SectionHeader } from "@/components/ui/Primitives";

export default function ConditionsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["models-classes"],
    queryFn: () => apiFetch<{ num_classes: number; classes: ClassEducation[] }>("/models/classes"),
  });

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-12 sm:px-6 lg:px-8">
      <SectionHeader
        eyebrow="Model Class Mapping"
        title="Supported nail condition categories"
        description="These 6 categories are dynamically sourced from the active model's class mapping. NailScan-AI cannot classify nail conditions outside this closed set."
      />
      <ResearchDisclosureBanner />

      {isLoading ? (
        <div className="grid gap-6 md:grid-cols-2">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Card key={i} className="h-52 animate-pulse p-6" />
          ))}
        </div>
      ) : (
        <div className="grid gap-6 md:grid-cols-2">
          {(data?.classes || []).map((c) => (
            <Card key={c.class_label} className="flex flex-col justify-between p-6">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="accent">{c.category_type}</Badge>
                  <span className="font-mono text-xs text-[var(--text-secondary)]">
                    idx:{c.class_index} • {c.class_label}
                  </span>
                </div>
                <h3 className="mt-3 text-lg font-semibold">{c.display_name}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {c.summary}
                </p>
                {c.visual_characteristics.length > 0 && (
                  <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-[var(--text-secondary)]">
                    {c.visual_characteristics.map((v) => (
                      <li key={v}>{v}</li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="mt-5 border-t border-[var(--border)] pt-3 text-xs text-[var(--text-primary)]">
                <span className="font-semibold">Next-step guidance: </span>
                <span className="text-[var(--text-secondary)]">{c.guidance}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
