from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings

# Curated, non-diagnostic educational summaries strictly for the 6 trained classes.
CLASS_EDUCATION: dict[str, dict[str, Any]] = {
    "acral_lentiginous_melanoma": {
        "display_name": "Acral Lentiginous Melanoma (Suspected Pattern)",
        "category_type": "Pigmented / High-Priority Evaluation Pattern",
        "summary": (
            "A rare form of melanoma that can appear on the palms, soles, or beneath the nail plate "
            "(subungual melanoma), often presenting as a dark longitudinal band or irregular pigmentation."
        ),
        "visual_characteristics": [
            "Dark brown or black vertical band (melanonychia) or irregular pigment under the nail",
            "Possible pigment extension onto the surrounding nail fold (Hutchinson sign)",
            "Nail plate splitting or dystrophy in advanced presentations",
        ],
        "guidance": (
            "Any new, darkening, widening, or irregular pigment band under a nail warrants prompt "
            "in-person evaluation by a board-certified dermatologist."
        ),
        "urgency_note": "Prompt dermatology evaluation recommended for pigmented nail changes.",
    },
    "blue_finger": {
        "display_name": "Blue Finger / Cyanotic Discoloration Pattern",
        "category_type": "Vascular / Discoloration Pattern",
        "summary": (
            "Bluish or purplish discoloration of the nail bed or fingertip, which can be associated "
            "with reduced peripheral oxygenation, cold-induced vasospasm, or localized circulatory changes."
        ),
        "visual_characteristics": [
            "Bluish, violaceous, or dusky tint visible through the nail plate",
            "May affect one or multiple digits depending on underlying cause",
        ],
        "guidance": (
            "If bluish discoloration is new, persistent, painful, or accompanied by shortness of breath "
            "or numbness, seek medical evaluation."
        ),
        "urgency_note": "Seek medical attention if accompanied by systemic symptoms or persistent pain.",
    },
    "clubbing": {
        "display_name": "Digital Clubbing Pattern",
        "category_type": "Structural / Curvature Pattern",
        "summary": (
            "Enlargement of the distal fingertips with increased longitudinal and transverse curvature "
            "of the nail plate and softening of the nail bed."
        ),
        "visual_characteristics": [
            "Bulbous or rounded fingertip contour",
            "Increased downward curvature of the nail plate (watch-glass appearance)",
            "Loss of the normal Lovibond angle at the nail fold",
        ],
        "guidance": (
            "Acquired digital clubbing can be associated with cardiopulmonary or gastrointestinal "
            "conditions and should be discussed with a primary care physician."
        ),
        "urgency_note": "Discuss new or progressive fingertip curvature changes with a physician.",
    },
    "healthy_nail": {
        "display_name": "Healthy Nail Appearance",
        "category_type": "Reference Appearance",
        "summary": (
            "Smooth, translucent nail plate with uniform pinkish nail bed and intact surrounding "
            "cuticle without prominent discoloration or structural deformity."
        ),
        "visual_characteristics": [
            "Even surface without deep pitting or pronounced thickening",
            "Consistent nail bed coloration and intact nail folds",
        ],
        "guidance": (
            "A Healthy Nail screening output does not rule out all dermatological or systemic conditions. "
            "Consult a healthcare professional if you have symptoms or concerns."
        ),
        "urgency_note": "Routine self-observation; seek care if symptoms develop.",
    },
    "onychogryphosis": {
        "display_name": "Onychogryphosis Pattern",
        "category_type": "Hypertrophic / Structural Pattern",
        "summary": (
            "Marked thickening, hardening, and curved overgrowth of the nail plate, commonly affecting "
            "the great toenail and often associated with trauma, pressure, or impaired peripheral circulation."
        ),
        "visual_characteristics": [
            "Opaque, yellowed, or brownish thickened nail plate",
            "Curved or ram's-horn-like growth pattern with surface ridges",
        ],
        "guidance": (
            "A podiatrist or dermatologist can evaluate thickened nails, rule out fungal infection, "
            "and provide safe nail-care management."
        ),
        "urgency_note": "Consider podiatry or dermatology consultation, especially with diabetes or neuropathy.",
    },
    "pitting": {
        "display_name": "Nail Pitting Pattern",
        "category_type": "Surface Texture Pattern",
        "summary": (
            "Small, shallow punctate depressions on the surface of the nail plate caused by localized "
            "disruptions in nail matrix keratinization."
        ),
        "visual_characteristics": [
            "Pinpoint or dimple-like surface indentations across one or more nails",
            "May occur in isolation or alongside skin/joint inflammatory conditions",
        ],
        "guidance": (
            "Nail pitting can be seen in dermatological conditions such as psoriasis or alopecia areata. "
            "A dermatologist can evaluate the cause if persistent."
        ),
        "urgency_note": "Routine dermatology consultation if persistent or accompanied by skin/joint symptoms.",
    },
}


def get_classes_with_education(classes: list[str]) -> list[dict[str, Any]]:
    items = []
    for idx, cls in enumerate(classes):
        edu = CLASS_EDUCATION.get(cls)
        items.append(
            {
                "class_index": idx,
                "class_label": cls,
                "display_name": edu["display_name"] if edu else cls.replace("_", " ").title(),
                "category_type": edu["category_type"] if edu else "Trained Category",
                "summary": edu["summary"] if edu else None,
                "visual_characteristics": edu["visual_characteristics"] if edu else [],
                "guidance": edu["guidance"] if edu else "Consult a qualified healthcare professional for evaluation.",
                "urgency_note": edu["urgency_note"] if edu else None,
            }
        )
    return items


def load_evaluation_artifacts() -> dict[str, Any]:
    """Read actual exported training/validation/test artifacts without fabricating missing values."""
    settings = get_settings()
    art = settings.resolved_artifacts_dir
    models_dir = art / "models"
    eval_dir = art / "evaluation"
    splits_dir = art / "manifests" / "splits"

    def _read_json(path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def _read_csv(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    inference_config = _read_json(models_dir / "inference_config.json") or {}
    test_metrics = _read_json(eval_dir / "test_metrics.json")
    classification_report = _read_json(eval_dir / "classification_report.json")
    ready_meta = _read_json(splits_dir / "ready.json") or {}

    benchmark_raw = _read_csv(eval_dir / "validation_benchmark.csv")
    benchmark = [
        {
            "model": row["model"],
            "val_macro_f1": float(row["val_macro_f1"]),
            "parameters": int(row["parameters"]),
            "is_champion": row["model"] == inference_config.get("architecture"),
        }
        for row in benchmark_raw
    ]

    histories: dict[str, list[dict[str, Any]]] = {}
    for arch in ("densenet201", "efficientnetv2_s", "resnet50"):
        rows = _read_csv(eval_dir / f"history_{arch}.csv")
        if rows:
            histories[arch] = [
                {
                    "epoch": int(r["epoch"]),
                    "train_loss": float(r["train_loss"]),
                    "val_loss": float(r["val_loss"]),
                    "val_macro_f1": float(r["val_macro_f1"]),
                }
                for r in rows
            ]

    # Split counts from actual CSV manifests
    split_summary: dict[str, Any] = {}
    for split_name in ("train", "val", "test"):
        rows = _read_csv(splits_dir / f"{split_name}.csv")
        per_class: dict[str, int] = {}
        for r in rows:
            lbl = r.get("label", "unknown")
            per_class[lbl] = per_class.get(lbl, 0) + 1
        split_summary[split_name] = {
            "total": len(rows),
            "per_class": per_class,
        }

    # Build confusion matrix from test_predictions.csv
    classes = inference_config.get("classes", [])
    confusion_matrix: list[list[int]] | None = None
    test_preds = _read_csv(eval_dir / "test_predictions.csv")
    if test_preds and classes:
        n = len(classes)
        cm = [[0 for _ in range(n)] for _ in range(n)]
        cls_to_i = {c: i for i, c in enumerate(classes)}
        for row in test_preds:
            t_raw = row.get("true")
            p_raw = row.get("predicted")
            ti = int(t_raw) if t_raw and t_raw.isdigit() else cls_to_i.get(t_raw, -1)
            pi = int(p_raw) if p_raw and p_raw.isdigit() else cls_to_i.get(p_raw, -1)
            if 0 <= ti < n and 0 <= pi < n:
                cm[ti][pi] += 1
        confusion_matrix = cm

    # Per-class metrics from classification_report.json
    per_class_metrics = []
    if classification_report and classes:
        for cls in classes:
            entry = classification_report.get(cls)
            if entry:
                per_class_metrics.append(
                    {
                        "class_label": cls,
                        "display_name": CLASS_EDUCATION.get(cls, {}).get(
                            "display_name", cls.replace("_", " ").title()
                        ),
                        "precision": float(entry["precision"]),
                        "recall": float(entry["recall"]),
                        "f1_score": float(entry["f1-score"]),
                        "support": int(entry["support"]),
                    }
                )

    return {
        "champion_architecture": inference_config.get("architecture"),
        "model_version": f"nailscan-{inference_config.get('architecture', 'unknown')}-v4",
        "dataset": {
            "source": ready_meta.get("dataset"),
            "seed": ready_meta.get("seed", inference_config.get("seed")),
            "split_limitation": inference_config.get("split_limitation"),
            "splits": split_summary,
            "total_images": sum(s["total"] for s in split_summary.values()),
        },
        "calibration": {
            "temperature": inference_config.get("temperature"),
            "confidence_threshold": inference_config.get("confidence_threshold"),
            "validation_coverage": inference_config.get("validation_coverage"),
            "abstain_all": inference_config.get("abstain_all"),
        },
        "validation_benchmark": benchmark,
        "internal_test_metrics": test_metrics,
        "external_validation_metrics": None,  # Explicitly unavailable; never fabricated
        "per_class_metrics": per_class_metrics,
        "confusion_matrix": {
            "labels": classes,
            "matrix": confusion_matrix,
        },
        "training_histories": histories,
        "artifacts_available": {
            "confusion_matrix_png": (eval_dir / "confusion_matrix.png").exists(),
            "gradcam_gallery_png": (eval_dir / "gradcam_gallery.png").exists(),
        },
        "disclosures": [
            "All test metrics are computed on an internal held-out test split (n=576), not external clinical validation.",
            "Dataset splitting was performed at the image level because patient identifiers were unavailable; patient overlap across splits cannot be ruled out.",
            "Confidence thresholding is exploratory and does not provide reliable out-of-distribution detection.",
            "Grad-CAM visualizations are qualitative interpretability aids and do not prove medical lesion localization.",
        ],
    }
