# NailScan-AI Model Card

> **Research Prototype Only — Not a Clinical Diagnostic Device**  
> This model is intended exclusively for academic research and decision-support exploration. It has **not** undergone external clinical validation, prospective clinical trials, or regulatory clearance (e.g., FDA, CE-MDR).

## 1. Model Details
- **Model Identifier:** `nailscan-densenet201-v4`
- **Champion Architecture:** `densenet201` (via `timm`, 18,104,454 parameters)
- **Candidate Models Benchmarked (Validation Macro F1):**
  - `densenet201`: **0.9880** (18,104,454 params) — **Selected Champion**
  - `efficientnetv2_s`: 0.9832 (20,185,174 params)
  - `resnet50`: 0.9652 (23,520,326 params)
- **Output Classes (6):**
  0. `acral_lentiginous_melanoma`
  1. `blue_finger`
  2. `clubbing`
  3. `healthy_nail`
  4. `onychogryphosis`
  5. `pitting`
- **Training Environment:** PyTorch `2.14.1+cu130`, `timm 1.0.31`, Python `3.13.16`, Random Seed `42`.
- **Calibration:** Post-hoc temperature scaling ($T = 1.6901872158050537$) with exploratory confidence threshold $\tau = 0.4505201280117035$.

## 2. Intended Use & Out-of-Scope Uses
- **Intended Use:** Research screening assistance, explainable AI demonstration (Grad-CAM), and dataset evaluation on visible nail photographs.
- **Out-of-Scope Uses:** Autonomous medical diagnosis, clinical triage without physician oversight, dermatological treatment recommendations, or ruling out serious pathology (including subungual melanoma) from a `healthy_nail` prediction.

## 3. Dataset & Splits
- **Source Dataset:** `nikhilgurav21/nail-disease-detection-dataset` (3,835 images total after deduplication audit).
- **Split Distribution (Image-Level Split, Seed 42):**
  - Training: 2,684 images (70%)
  - Validation: 575 images (15%)
  - Internal Test: 576 images (15%)
- **Critical Caveat:** Splits were performed at the **image level** because patient identifiers were unavailable in the source dataset. Patient overlap across train/val/test splits cannot be ruled out.

## 4. Internal Test Set Performance (n = 576)
> These metrics reflect **internal held-out test performance only** and must **not** be interpreted as real-world clinical accuracy.

| Metric | Value |
|---|---|
| Accuracy | 98.44% (`0.984375`) |
| Balanced Accuracy | 98.59% (`0.985851`) |
| Macro F1 | 98.55% (`0.985486`) |
| Macro F1 95% Bootstrap CI (image-level) | `[0.9758, 0.9938]` |
| Weighted F1 | 98.44% (`0.984376`) |
| Macro OvR ROC-AUC | 0.9996 (`0.999648`) |
| Log Loss | 0.0510 |
| Multiclass Brier Score | 0.0242 |
| Expected Calibration Error (15 bins) | 0.0110 |
| Coverage / Selective Accuracy at $\tau$ | 100.0% / 98.44% |

### Per-Class Internal Test Metrics
| Class | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| `acral_lentiginous_melanoma` | 0.9825 | 0.9912 | 0.9868 | 113 |
| `blue_finger` | 0.9677 | 0.9783 | 0.9730 | 92 |
| `clubbing` | 0.9913 | 0.9661 | 0.9785 | 118 |
| `healthy_nail` | 1.0000 | 1.0000 | 1.0000 | 51 |
| `onychogryphosis` | 1.0000 | 1.0000 | 1.0000 | 104 |
| `pitting` | 0.9697 | 0.9796 | 0.9746 | 98 |

## 5. Explainability
- **Method:** Gradient-weighted Class Activation Mapping (Grad-CAM) over the final convolutional feature map (`features.norm5` for DenseNet-201).
- **Interpretation:** Highlights spatial regions that contributed most strongly to the predicted logit. Grad-CAM is qualitative and does **not** prove clinical lesion localization.
