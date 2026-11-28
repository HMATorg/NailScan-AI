# Model Artifact Audit Report (`nailscan_persistent_v4.zip`)

**Audit Status:** PASSED — All 25 archive entries verified, SHA-256 matched, zero unsafe paths or symlinks, all 4 `.pth` checkpoints loaded strictly (`strict=True`, `weights_only=True`) with `timm 1.0.31` and `torch 2.14.1`.

## 1. Archive Integrity
- **Archive:** `nailscan_persistent_v4.zip`
- **Expected SHA-256:** `f82b6527d8a06ab3cd5fe7f381c5fd09b9f57ccde2b790cc90417e05ff5a4738`
- **Computed SHA-256:** `f82b6527d8a06ab3cd5fe7f381c5fd09b9f57ccde2b790cc90417e05ff5a4738` (**Match: True**)
- **ZIP CRC Test (`testzip()`):** `None` (no corrupted entries)
- **Unsafe Paths / Symlinks:** `0` unsafe paths, `0` symlinks
- **Total Files Installed:** `25` (inventoried in [ARTIFACT_INVENTORY.json](file:///d:/NailScan-AI/docs/ARTIFACT_INVENTORY.json))

## 2. Checkpoint Structure & Strict Loading Verification
Every `.pth` checkpoint stores a dictionary with keys: `arch_key`, `timm_name`, `num_classes`, `classes`, `val_macro_f1`, `preprocessing`, and `state_dict`.

| Checkpoint File | `arch_key` | `timm_name` | Classes | Parameters | Val Macro F1 | SHA-256 (prefix) | Strict Load |
|---|---|---|---:|---:|---:|---|---|
| `champion_cnn.pth` | `densenet201` | `densenet201` | 6 | 18,104,454 | `0.987991` | `c01a95cdd0f1a643` | PASS |
| `densenet201_best.pth` | `densenet201` | `densenet201` | 6 | 18,104,454 | `0.987991` | `c01a95cdd0f1a643` | PASS |
| `efficientnetv2_s_best.pth` | `efficientnetv2_s` | `tf_efficientnetv2_s.in21k_ft_in1k` | 6 | 20,185,174 | `0.983178` | `f19d6b3a301c7f68` | PASS |
| `resnet50_best.pth` | `resnet50` | `resnet50` | 6 | 23,520,326 | `0.965180` | `44361506a1cfccc5` | PASS |

- `champion_cnn.pth` is byte-identical to `densenet201_best.pth`.
- Output logits tensor shape verified as `(1, 6)`, matching `class_mapping.json`.

## 3. Extracted Preprocessing & Calibration Contract
- **EXIF Orientation:** `exif_transpose = true`
- **Color Conversion:** `RGB`
- **Resize Strategy:** `square_pad_128_bicubic` (aspect-ratio-preserving centered square pad with RGB `(128, 128, 128)`, then `BICUBIC` resize to `224x224`)
- **Normalization:** `mean = [0.485, 0.456, 0.406]`, `std = [0.229, 0.224, 0.225]`
- **Temperature Scaling:** `T = 1.6901872158050537`
- **Confidence / Abstention Threshold:** `0.4505201280117035` (`abstain_all = false`, `validation_coverage = 1.0`)
- **Grad-CAM Target Layer:** `features.norm5` (DenseNet-201), `layer4` (ResNet-50), `conv_head` (EfficientNetV2-S). Verified end-to-end on CPU in `557 ms`.

## 4. Dataset Split Audit
- Source: `nikhilgurav21/nail-disease-detection-dataset`, seed `42`
- Train: `2,684` | Validation: `575` | Internal Test: `576` | Total: `3,835`
- `rejected.csv`: 0 rejected rows
- Disclosed Limitation: Image-level split; patient IDs unavailable; no external validation dataset present.
