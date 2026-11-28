"""Verify all trained .pth checkpoints, real inference, quality assessment, and Grad-CAM."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import timm
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.modules.explainability.gradcam import gradcam_engine
from app.modules.inference.engine import inference_engine
from app.modules.quality.service import quality_engine


def main() -> None:
    models_dir = ROOT / "artifacts" / "models"
    print("=== CHECKPOINT VERIFICATION ===")
    for fname in [
        "champion_cnn.pth",
        "densenet201_best.pth",
        "efficientnetv2_s_best.pth",
        "resnet50_best.pth",
    ]:
        p = models_dir / fname
        raw = torch.load(p, map_location="cpu", weights_only=True)
        arch_key = raw.get("arch_key")
        timm_name = raw.get("timm_name")
        num_classes = raw.get("num_classes")
        sd = raw["state_dict"]
        m = timm.create_model(timm_name, pretrained=False, num_classes=num_classes)
        m.load_state_dict(sd, strict=True)
        nparams = sum(param.numel() for param in m.parameters())
        print(
            f"PASS {fname}: arch_key={arch_key}, timm_name={timm_name}, "
            f"num_classes={num_classes}, params={nparams}, val_macro_f1={raw.get('val_macro_f1'):.6f}"
        )

    print("\n=== CHAMPION ENGINE & GRAD-CAM VERIFICATION ===")
    inference_engine.initialize()
    rng = np.random.default_rng(42)
    arr = rng.integers(60, 200, size=(240, 320, 3), dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)

    q_res, decoded = quality_engine.assess(buf.getvalue())
    print(f"Quality: status={q_res.status}, checks={len(q_res.checks)}")
    assert decoded is not None

    out = inference_engine.predict_sync(decoded)
    prob_sum = sum(p.probability for p in out.predictions)
    print(
        f"Inference: outcome={out.outcome}, top={out.predicted_class} "
        f"({out.calibrated_confidence:.4f}), prob_sum={prob_sum:.6f}, duration_ms={out.duration_ms}"
    )
    assert abs(prob_sum - 1.0) < 1e-4

    cam = gradcam_engine.generate_sync(
        inference_engine,
        decoded,
        out.input_tensor,
        out.predicted_index,
        out.predicted_class,
        out.letterbox,
    )
    print(
        f"Grad-CAM: layer={cam.target_layer}, heatmap_bytes={len(cam.heatmap_png)}, "
        f"overlay_bytes={len(cam.overlay_png)}, duration_ms={cam.duration_ms}"
    )
    print("ALL ARTIFACT & PIPELINE CHECKS PASSED.")


if __name__ == "__main__":
    main()
