"""Benchmark actual CPU inference, quality assessment, and Grad-CAM latency (p50/p95/p99)."""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.modules.explainability.gradcam import gradcam_engine
from app.modules.inference.engine import inference_engine
from app.modules.quality.service import quality_engine


def main() -> None:
    inference_engine.initialize()
    rng = np.random.default_rng(123)
    arr = rng.integers(60, 210, size=(480, 640, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=92)
    raw = buf.getvalue()

    q_times, inf_times, cam_times = [], [], []
    runs = 10
    for _ in range(runs):
        t0 = time.perf_counter()
        _, img = quality_engine.assess(raw)
        q_times.append((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        out = inference_engine.predict_sync(img)
        inf_times.append((time.perf_counter() - t1) * 1000)

        t2 = time.perf_counter()
        gradcam_engine.generate_sync(
            inference_engine, img, out.input_tensor, out.predicted_index, out.predicted_class, out.letterbox
        )
        cam_times.append((time.perf_counter() - t2) * 1000)

    def stats(xs: list[float]) -> dict:
        a = np.array(xs)
        return {
            "runs": len(xs),
            "p50_ms": round(float(np.percentile(a, 50)), 1),
            "p95_ms": round(float(np.percentile(a, 95)), 1),
            "p99_ms": round(float(np.percentile(a, 99)), 1),
            "mean_ms": round(float(a.mean()), 1),
        }

    report = {
        "device": str(inference_engine.device),
        "architecture": inference_engine.architecture,
        "input_resolution": "640x480",
        "quality_assessment": stats(q_times),
        "inference": stats(inf_times),
        "gradcam": stats(cam_times),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
