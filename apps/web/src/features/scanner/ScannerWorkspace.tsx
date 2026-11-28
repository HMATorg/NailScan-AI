"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  BookOpen,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Eye,
  FileText,
  Loader2,
  Network,
  RefreshCw,
  RotateCw,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  SwitchCamera,
  Upload,
  XCircle,
} from "lucide-react";
import { API_BASE, apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/components/providers";
import type {
  AgentEventStreamItem,
  QualityDetails,
  Screening,
  SymptomQuestionnaire,
} from "@/types/api";
import { Badge, Card } from "@/components/ui/Primitives";

interface LocalPreviewFeedback {
  brightness: number;
  sharpnessHint: "ok" | "low";
  warnings: string[];
}

const AGENT_ROSTER = [
  { id: "A01", name: "Image Quality Agent", icon: Sparkles },
  { id: "A02", name: "Classification Agent", icon: Cpu },
  { id: "A03", name: "Explainability Agent", icon: Eye },
  { id: "A04", name: "Knowledge Agent", icon: BookOpen },
  { id: "A05", name: "Screening Agent", icon: Stethoscope },
  { id: "A06", name: "Report Agent", icon: FileText },
  { id: "A07", name: "Master Orchestration Agent", icon: Network },
];

export function ScannerWorkspace() {
  const router = useRouter();
  const { user } = useAuth();

  const [mode, setMode] = useState<"upload" | "camera">("upload");
  const [facingMode, setFacingMode] = useState<"environment" | "user">("environment");
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [cameraActive, setCameraActive] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [rotation, setRotation] = useState(0);
  const [localFeedback, setLocalFeedback] = useState<LocalPreviewFeedback | null>(null);

  const [consent, setConsent] = useState(false);
  const [saveToHistory, setSaveToHistory] = useState(true);
  const [bodySite, setBodySite] = useState("");
  const [userNotes, setUserNotes] = useState("");

  // Optional Symptom Questionnaire (A05)
  const [showSymptoms, setShowSymptoms] = useState(false);
  const [symptoms, setSymptoms] = useState<SymptomQuestionnaire>({
    symptom_duration: "",
    pain: false,
    swelling: false,
    bleeding: false,
    discharge: false,
    recent_injury: false,
    rapid_changes: false,
    fever: false,
  });

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [serverQuality, setServerQuality] = useState<QualityDetails | null>(null);
  const [activeScreeningId, setActiveScreeningId] = useState<string | null>(null);
  const [agentStates, setAgentStates] = useState<
    Record<string, { status: string; message: string; duration_ms?: number | null }>
  >({});
  const [dragActive, setDragActive] = useState(false);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  }, []);

  const startCamera = useCallback(
    async (facing: "environment" | "user") => {
      stopCamera();
      setCameraError(null);
      if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia) {
        setCameraError(
          "Camera access is unavailable in this browser or requires a secure HTTPS/localhost context. Please use image upload instead."
        );
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: facing },
            width: { ideal: 1280 },
            height: { ideal: 960 },
          },
          audio: false,
        });
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
        }
        setCameraActive(true);
      } catch (err) {
        const msg =
          err instanceof DOMException && err.name === "NotAllowedError"
            ? "Camera permission was denied. Enable camera access in browser settings or upload an image file."
            : "Unable to access camera hardware. Please upload an image from your device.";
        setCameraError(msg);
      }
    },
    [stopCamera]
  );

  useEffect(() => {
    if (mode === "camera" && !previewUrl) {
      startCamera(facingMode);
    } else {
      stopCamera();
    }
    return () => stopCamera();
  }, [mode, facingMode, previewUrl, startCamera, stopCamera]);

  const analyzePreviewLocally = useCallback((imgUrl: string) => {
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      const w = Math.min(256, img.width);
      const h = Math.min(256, img.height);
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(img, 0, 0, w, h);
      const data = ctx.getImageData(0, 0, w, h).data;
      let sum = 0;
      let gradSum = 0;
      const n = w * h;
      for (let i = 0; i < data.length; i += 4) {
        const lum = 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
        sum += lum;
        if (i >= 4) {
          const prevLum = 0.299 * data[i - 4] + 0.587 * data[i - 3] + 0.114 * data[i - 2];
          gradSum += Math.abs(lum - prevLum);
        }
      }
      const brightness = sum / n;
      const avgGrad = gradSum / n;
      const warnings: string[] = [];
      if (img.width < 224 || img.height < 224) {
        warnings.push(`Low resolution (${img.width}×${img.height}px). Move closer for sharper detail.`);
      }
      if (brightness < 45) warnings.push("Lighting appears dark. Move to brighter indirect light.");
      if (brightness > 225) warnings.push("Image appears overexposed. Avoid direct flash glare.");
      if (avgGrad < 4.5) warnings.push("Image may be blurry or low-contrast. Hold steady and refocus.");

      setLocalFeedback({
        brightness: Math.round(brightness),
        sharpnessHint: avgGrad < 4.5 ? "low" : "ok",
        warnings,
      });
    };
    img.src = imgUrl;
  }, []);

  const handleSelectedFile = useCallback(
    (selected: File) => {
      setError(null);
      setServerQuality(null);
      setRotation(0);
      setFile(selected);
      const url = URL.createObjectURL(selected);
      setPreviewUrl(url);
      analyzePreviewLocally(url);
    },
    [analyzePreviewLocally]
  );

  const captureFromCamera = () => {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 960;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const captured = new File([blob], `nail-capture-${Date.now()}.jpg`, {
          type: "image/jpeg",
        });
        stopCamera();
        handleSelectedFile(captured);
      },
      "image/jpeg",
      0.92
    );
  };

  const resetCapture = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl(null);
    setLocalFeedback(null);
    setServerQuality(null);
    setError(null);
    setRotation(0);
  };

  const prepareRotatedBlob = async (sourceFile: File, deg: number): Promise<File> => {
    if (deg % 360 === 0) return sourceFile;
    const bmp = await createImageBitmap(sourceFile);
    const rad = (deg * Math.PI) / 180;
    const swap = deg % 180 !== 0;
    const canvas = document.createElement("canvas");
    canvas.width = swap ? bmp.height : bmp.width;
    canvas.height = swap ? bmp.width : bmp.height;
    const ctx = canvas.getContext("2d")!;
    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.rotate(rad);
    ctx.drawImage(bmp, -bmp.width / 2, -bmp.height / 2);
    return new Promise((resolve) => {
      canvas.toBlob(
        (blob) => {
          resolve(blob ? new File([blob], sourceFile.name, { type: "image/jpeg" }) : sourceFile);
        },
        "image/jpeg",
        0.92
      );
    });
  };

  const handleSubmitScreening = async () => {
    if (!file) {
      setError("Please capture or upload a nail photograph first.");
      return;
    }
    if (!consent) {
      setError("Please confirm consent before submitting.");
      return;
    }

    setError(null);
    setSubmitting(true);
    setServerQuality(null);
    setAgentStates({
      A07: { status: "RUNNING", message: "Initializing multi-agent workflow..." },
    });

    try {
      const idempotencyKey =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random()}`;

      const created = await apiFetch<Screening>("/screenings", {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({
          consent_granted: true,
          consent_version: "1.0",
          body_site: bodySite.trim() || null,
          user_notes: userNotes.trim() || null,
          save_to_history: user ? saveToHistory : false,
        }),
      });
      setActiveScreeningId(created.id);

      const uploadFile = await prepareRotatedBlob(file, rotation);
      const fd = new FormData();
      fd.append("file", uploadFile);
      const uploadRes = await apiFetch<{
        screening_id: string;
        quality: QualityDetails;
        accepted: boolean;
      }>(`/screenings/${created.id}/image`, {
        method: "POST",
        body: fd,
      });
      setServerQuality(uploadRes.quality);

      const hasAnySymptom =
        Boolean(symptoms.symptom_duration?.trim()) ||
        Boolean(
          symptoms.pain ||
            symptoms.swelling ||
            symptoms.bleeding ||
            symptoms.discharge ||
            symptoms.recent_injury ||
            symptoms.rapid_changes ||
            symptoms.fever
        );

      // Start the 7-agent orchestrated workflow (even if quality rejected and symptoms reported!)
      if (!uploadRes.accepted && !hasAnySymptom) {
        setSubmitting(false);
        setError(
          uploadRes.quality.guidance.join(" ") ||
            "Image did not meet minimum technical quality requirements. Please retake."
        );
        return;
      }

      const es = new EventSource(`${API_BASE}/screenings/${created.id}/workflow/events`, {
        withCredentials: true,
      });

      const goResult = () => {
        es.close();
        router.push(`/screenings/${created.id}`);
      };

      es.onmessage = (msg) => {
        try {
          const evt = JSON.parse(msg.data) as AgentEventStreamItem;
          if (evt.agent_id) {
            setAgentStates((prev) => ({
              ...prev,
              [evt.agent_id]: {
                status: evt.status,
                message: evt.message,
                duration_ms: evt.duration_ms,
              },
            }));
          }
          if (
            evt.event_type === "WORKFLOW_COMPLETED" ||
            evt.event_type === "WORKFLOW_COMPLETED_WITH_WARNINGS"
          ) {
            goResult();
          } else if (
            evt.event_type === "WORKFLOW_FAILED" ||
            evt.event_type === "WORKFLOW_CANCELLED"
          ) {
            es.close();
            setSubmitting(false);
            setError(evt.message || "Multi-agent workflow did not complete.");
          }
        } catch {
          // ignore keepalives
        }
      };

      es.onerror = () => {
        es.close();
        const poll = async () => {
          try {
            const wf = await apiFetch<{ status: string }>(`/screenings/${created.id}/workflow`);
            if (
              wf.status === "COMPLETED" ||
              wf.status === "COMPLETED_WITH_WARNINGS" ||
              wf.status === "REJECTED"
            ) {
              router.push(`/screenings/${created.id}`);
              return;
            }
            if (wf.status === "FAILED" || wf.status === "CANCELLED") {
              setSubmitting(false);
              setError(`Workflow ended with status: ${wf.status}`);
              return;
            }
            setTimeout(poll, 1000);
          } catch {
            setTimeout(poll, 1000);
          }
        };
        poll();
      };

      await apiFetch(`/screenings/${created.id}/workflow/start`, {
        method: "POST",
        headers: { "Idempotency-Key": `wf-${idempotencyKey}` },
        body: JSON.stringify({
          symptoms: hasAnySymptom ? symptoms : null,
          generate_gradcam: true,
          generate_report: true,
          sync: false,
        }),
      });
    } catch (err) {
      setSubmitting(false);
      setError(err instanceof ApiError ? err.message : "Unable to complete screening submission.");
    }
  };

  const handleCancel = async () => {
    if (!activeScreeningId) return;
    try {
      await apiFetch(`/screenings/${activeScreeningId}/workflow/cancel`, { method: "POST" });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-[var(--accent)]">
            Multi-Agent AI Screening
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
            Capture or upload a nail photograph
          </h1>
        </div>
        <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1">
          <button
            type="button"
            onClick={() => {
              resetCapture();
              setMode("upload");
            }}
            className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-sm font-medium transition-colors ${
              mode === "upload"
                ? "bg-[var(--accent)] text-white dark:text-[#0B1110]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Upload className="h-4 w-4" />
            Upload Photo
          </button>
          <button
            type="button"
            onClick={() => {
              resetCapture();
              setMode("camera");
            }}
            className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-sm font-medium transition-colors ${
              mode === "camera"
                ? "bg-[var(--accent)] text-white dark:text-[#0B1110]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Camera className="h-4 w-4" />
            Live Camera
          </button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Capture / Upload Stage */}
        <Card className="p-5 lg:col-span-7">
          {!previewUrl ? (
            mode === "camera" ? (
              <div className="space-y-4">
                <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-black">
                  <video ref={videoRef} playsInline muted className="h-full w-full object-cover" />
                  {cameraActive && (
                    <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                      <div className="h-48 w-36 rounded-[45%] border-2 border-dashed border-white/85 shadow-[0_0_0_9999px_rgba(0,0,0,0.35)]" />
                      <span className="absolute bottom-3 rounded-full bg-black/65 px-3 py-1 text-xs text-white">
                        Center a single nail inside the guide in even light
                      </span>
                    </div>
                  )}
                  {cameraError && (
                    <div className="absolute inset-0 flex flex-col items-center justify-center bg-[var(--surface)] p-6 text-center">
                      <AlertTriangle className="h-8 w-8 text-[var(--warning)]" />
                      <p className="mt-3 max-w-sm text-sm text-[var(--text-secondary)]">
                        {cameraError}
                      </p>
                      <button
                        type="button"
                        onClick={() => setMode("upload")}
                        className="mt-4 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white dark:text-[#0B1110]"
                      >
                        Switch to File Upload
                      </button>
                    </div>
                  )}
                </div>

                {cameraActive && (
                  <div className="flex items-center justify-between gap-3">
                    <button
                      type="button"
                      onClick={() =>
                        setFacingMode((f) => (f === "environment" ? "user" : "environment"))
                      }
                      className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] px-3.5 py-2 text-sm font-medium hover:bg-[var(--bg-primary)]"
                    >
                      <SwitchCamera className="h-4 w-4" />
                      Flip Camera
                    </button>
                    <button
                      type="button"
                      onClick={captureFromCamera}
                      className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
                    >
                      <Camera className="h-4 w-4" />
                      Capture Nail Photo
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragActive(false);
                  const dropped = e.dataTransfer.files?.[0];
                  if (dropped) handleSelectedFile(dropped);
                }}
                className={`flex aspect-[4/3] flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
                  dragActive
                    ? "border-[var(--accent)] bg-[var(--accent-soft)]/40"
                    : "border-[var(--border)] bg-[var(--bg-primary)]"
                }`}
              >
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--accent-soft)] text-[var(--accent)]">
                  <Upload className="h-6 w-6" />
                </span>
                <p className="mt-4 text-base font-medium">
                  Drop a nail photograph here, or browse files
                </p>
                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  JPEG, PNG, or WebP up to 10 MB • EXIF metadata is stripped automatically
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={(e) => {
                    const selected = e.target.files?.[0];
                    if (selected) handleSelectedFile(selected);
                  }}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="mt-5 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--accent-hover)] dark:text-[#0B1110]"
                >
                  Select Image
                </button>
              </div>
            )
          ) : (
            <div className="space-y-4">
              <div className="relative flex aspect-[4/3] items-center justify-center overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-primary)]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={previewUrl}
                  alt="Captured nail preview"
                  style={{ transform: `rotate(${rotation}deg)` }}
                  className="max-h-full max-w-full object-contain transition-transform"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setRotation((r) => (r + 90) % 360)}
                    disabled={submitting}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-primary)]"
                  >
                    <RotateCw className="h-3.5 w-3.5" />
                    Rotate 90°
                  </button>
                  <button
                    type="button"
                    onClick={resetCapture}
                    disabled={submitting}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-primary)]"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Retake / Replace
                  </button>
                </div>
                {localFeedback && (
                  <Badge variant={localFeedback.warnings.length > 0 ? "warning" : "success"}>
                    {localFeedback.warnings.length > 0
                      ? "Preview quality warning"
                      : "Preview quality looks clear"}
                  </Badge>
                )}
              </div>

              {localFeedback && localFeedback.warnings.length > 0 && (
                <div className="rounded-lg border border-amber-500/30 bg-amber-50/60 p-3 text-xs text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                  <p className="font-semibold">Local preview feedback:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {localFeedback.warnings.map((w) => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Card>

        {/* Right: Details, Optional Symptoms, Consent & Live Multi-Agent Activity */}
        <Card className="flex flex-col justify-between p-5 lg:col-span-5">
          <div className="space-y-4">
            <h2 className="text-base font-semibold">Screening Details & Agent Pipeline</h2>

            <div>
              <label htmlFor="bodySite" className="block text-xs font-medium text-[var(--text-secondary)]">
                Nail location (optional)
              </label>
              <input
                id="bodySite"
                type="text"
                value={bodySite}
                onChange={(e) => setBodySite(e.target.value)}
                disabled={submitting}
                placeholder="e.g., Right index fingernail, left great toenail"
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] px-3 py-2 text-sm"
              />
            </div>

            {/* Optional Symptom Questionnaire (A05 Screening Agent) */}
            <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)]">
              <button
                type="button"
                onClick={() => setShowSymptoms((s) => !s)}
                disabled={submitting}
                className="flex w-full items-center justify-between px-3.5 py-2.5 text-left text-xs font-semibold"
              >
                <span>Optional Symptom Questionnaire (A05 Screening Agent)</span>
                {showSymptoms ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </button>
              {showSymptoms && (
                <div className="space-y-3 border-t border-[var(--border)] px-3.5 py-3 text-xs">
                  <p className="text-[var(--text-secondary)]">
                    All questions are optional. Reported warning symptoms are evaluated independently
                    of image quality or AI confidence.
                  </p>
                  <div className="grid grid-cols-2 gap-2">
                    {(
                      [
                        ["pain", "Pain"],
                        ["swelling", "Swelling"],
                        ["bleeding", "Bleeding"],
                        ["discharge", "Discharge"],
                        ["recent_injury", "Recent injury"],
                        ["rapid_changes", "Rapid changes"],
                        ["fever", "Fever"],
                      ] as const
                    ).map(([key, label]) => (
                      <label key={key} className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={Boolean(symptoms[key])}
                          onChange={(e) =>
                            setSymptoms((prev) => ({ ...prev, [key]: e.target.checked }))
                          }
                          className="h-3.5 w-3.5 accent-[var(--accent)]"
                        />
                        <span>{label}</span>
                      </label>
                    ))}
                  </div>
                  <input
                    type="text"
                    value={symptoms.symptom_duration || ""}
                    onChange={(e) =>
                      setSymptoms((prev) => ({ ...prev, symptom_duration: e.target.value }))
                    }
                    placeholder="Duration (e.g., 2 weeks, 3 months)"
                    className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs"
                  />
                </div>
              )}
            </div>

            <div>
              <label htmlFor="userNotes" className="block text-xs font-medium text-[var(--text-secondary)]">
                Observation notes (optional)
              </label>
              <textarea
                id="userNotes"
                rows={2}
                value={userNotes}
                onChange={(e) => setUserNotes(e.target.value)}
                disabled={submitting}
                placeholder="Additional context..."
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] px-3 py-2 text-sm"
              />
            </div>

            {user && (
              <label className="flex items-start gap-2.5 text-xs text-[var(--text-secondary)]">
                <input
                  type="checkbox"
                  checked={saveToHistory}
                  onChange={(e) => setSaveToHistory(e.target.checked)}
                  disabled={submitting}
                  className="mt-0.5 h-4 w-4 accent-[var(--accent)]"
                />
                <span>Save this screening to my personal history for future comparison and PDF export.</span>
              </label>
            )}

            <label className="flex items-start gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-3 text-xs">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                disabled={submitting}
                className="mt-0.5 h-4 w-4 accent-[var(--accent)]"
              />
              <span className="leading-relaxed text-[var(--text-secondary)]">
                I consent to private processing of this nail photograph with EXIF metadata stripped.
              </span>
            </label>

            {error && (
              <div role="alert" className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-[var(--error)]">
                <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {serverQuality && !submitting && (
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-primary)] p-3 text-xs">
                <p className="font-semibold">Server Quality Result: {serverQuality.status}</p>
              </div>
            )}

            {/* Live 7-Agent Activity Panel */}
            {submitting && (
              <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--bg-primary)] p-4">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-2 text-xs font-semibold text-[var(--accent)]">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Multi-Agent Orchestration Live
                  </span>
                  <button
                    type="button"
                    onClick={handleCancel}
                    className="text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--error)]"
                  >
                    Cancel
                  </button>
                </div>
                <ul className="mt-2 space-y-2 text-xs">
                  {AGENT_ROSTER.map((ag) => {
                    const st = agentStates[ag.id];
                    const statusVal = st?.status || "PENDING";
                    const Icon = ag.icon;
                    return (
                      <li key={ag.id} className="flex items-start justify-between gap-2">
                        <div className="flex items-start gap-2">
                          {statusVal === "RUNNING" ? (
                            <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-[var(--accent)]" />
                          ) : statusVal === "SUCCEEDED" || statusVal === "COMPLETED" ? (
                            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success)]" />
                          ) : statusVal === "FAILED" ? (
                            <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--error)]" />
                          ) : (
                            <Icon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]" />
                          )}
                          <div>
                            <p className="font-medium text-[var(--text-primary)]">
                              {ag.id} — {ag.name}
                            </p>
                            {st?.message && (
                              <p className="text-[11px] text-[var(--text-secondary)]">{st.message}</p>
                            )}
                          </div>
                        </div>
                        <span className="tabular-nums shrink-0 text-[11px] text-[var(--text-secondary)]">
                          {st?.duration_ms ? `${st.duration_ms} ms` : statusVal}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}
          </div>

          <div className="mt-6 space-y-2 border-t border-[var(--border)] pt-4">
            <button
              type="button"
              disabled={!file || !consent || submitting}
              onClick={handleSubmitScreening}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[var(--accent)] py-3 text-sm font-medium text-white transition-colors hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-50 dark:text-[#0B1110]"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Running 7-Agent Screening Workflow...
                </>
              ) : (
                <>
                  <ShieldCheck className="h-4 w-4" />
                  Submit for Multi-Agent Screening
                </>
              )}
            </button>
            {!user && (
              <p className="text-center text-[11px] text-[var(--text-secondary)]">
                Guest session: images are ephemeral and not permanently retained.
              </p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
