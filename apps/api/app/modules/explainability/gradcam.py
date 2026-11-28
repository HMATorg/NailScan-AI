from __future__ import annotations

import asyncio
import io
import time
from dataclasses import dataclass

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.inference.engine import (
    SUPPORTED_ARCHITECTURES,
    InferenceEngine,
    LetterboxMetadata,
)

logger = get_logger("gradcam")


@dataclass
class GradCAMOutput:
    target_class: str
    target_layer: str
    heatmap_png: bytes
    overlay_png: bytes
    duration_ms: int


class GradCAMEngine:
    """Real gradient-based Grad-CAM supporting DenseNet-201, ResNet-50, and EfficientNetV2-S.
    Runs in an isolated gradient-enabled context and unpads letterboxed coordinates back to
    the original image dimensions.
    """

    def __init__(self) -> None:
        self._semaphore: asyncio.Semaphore | None = None

    def _resolve_target_module(self, model: torch.nn.Module, architecture: str) -> tuple[str, torch.nn.Module]:
        layer_name = SUPPORTED_ARCHITECTURES.get(architecture)
        if not layer_name:
            raise ValueError(f"Grad-CAM target layer not configured for architecture '{architecture}'")
        module: torch.nn.Module = model
        for part in layer_name.split("."):
            if not hasattr(module, part):
                raise AttributeError(f"Layer '{layer_name}' not found on model '{architecture}'")
            module = getattr(module, part)
        return layer_name, module

    def _unpad_cam_to_original(self, cam_224: np.ndarray, meta: LetterboxMetadata) -> np.ndarray:
        """Reverse square_pad_128_bicubic so the heatmap aligns pixel-for-pixel with the original image."""
        scale = meta.target_size / float(meta.side)
        x0 = int(round(meta.pad_left * scale))
        y0 = int(round(meta.pad_top * scale))
        w_scaled = max(1, int(round(meta.orig_w * scale)))
        h_scaled = max(1, int(round(meta.orig_h * scale)))
        x1 = min(meta.target_size, x0 + w_scaled)
        y1 = min(meta.target_size, y0 + h_scaled)
        cropped = cam_224[y0:y1, x0:x1]
        if cropped.size == 0:
            cropped = cam_224
        aligned = cv2.resize(cropped, (meta.orig_w, meta.orig_h), interpolation=cv2.INTER_CUBIC)
        aligned = np.clip(aligned, 0.0, 1.0)
        return aligned

    def generate_sync(
        self,
        engine: InferenceEngine,
        original_image: Image.Image,
        input_tensor_cpu: torch.Tensor,
        target_index: int,
        target_class: str,
        letterbox: LetterboxMetadata,
        alpha: float = 0.45,
    ) -> GradCAMOutput:
        t0 = time.perf_counter()
        model = engine.model
        arch = engine.architecture
        device = engine.device

        layer_name, target_module = self._resolve_target_module(model, arch)
        activations: list[torch.Tensor] = []
        gradients: list[torch.Tensor] = []

        def fwd_hook(_module, _inp, out):
            act = F.relu(out, inplace=False) if arch.startswith("densenet") else out
            activations.append(act)

        def bwd_hook(_module, _grad_in, grad_out):
            gradients.append(grad_out[0])

        h_fwd = target_module.register_forward_hook(fwd_hook)
        h_bwd = target_module.register_full_backward_hook(bwd_hook)

        try:
            # Explicit separate gradient-enabled context (never reuse inference_mode tensors)
            with torch.enable_grad():
                x = input_tensor_cpu.clone().detach().to(device).requires_grad_(True)
                model.zero_grad(set_to_none=True)
                logits = model(x)
                score = logits[0, target_index]
                score.backward()

            if not activations or not gradients:
                raise RuntimeError("Grad-CAM hooks failed to capture activations or gradients.")

            act = activations[0].detach()[0]  # (C, H, W)
            grad = gradients[0].detach()[0]   # (C, H, W)
            weights = grad.mean(dim=(1, 2), keepdim=True)  # (C, 1, 1)
            cam = (weights * act).sum(dim=0)
            cam = F.relu(cam)

            cam_np = cam.cpu().numpy().astype(np.float32)
            cam_min, cam_max = float(cam_np.min()), float(cam_np.max())
            if cam_max - cam_min > 1e-8:
                cam_np = (cam_np - cam_min) / (cam_max - cam_min)
            else:
                cam_np = np.zeros_like(cam_np, dtype=np.float32)

            cam_224 = cv2.resize(
                cam_np,
                (letterbox.target_size, letterbox.target_size),
                interpolation=cv2.INTER_CUBIC,
            )
            cam_aligned = self._unpad_cam_to_original(cam_224, letterbox)

            # Render standalone colorized heatmap (TURBO colormap -> RGB)
            heat_u8 = np.uint8(np.clip(cam_aligned * 255.0, 0, 255))
            heat_bgr = cv2.applyColorMap(heat_u8, cv2.COLORMAP_TURBO)
            heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)

            orig_rgb = np.asarray(original_image.convert("RGB"), dtype=np.uint8)
            if orig_rgb.shape[:2] != heat_rgb.shape[:2]:
                heat_rgb = cv2.resize(
                    heat_rgb, (orig_rgb.shape[1], orig_rgb.shape[0]), interpolation=cv2.INTER_CUBIC
                )

            overlay_rgb = np.uint8(
                np.clip((1.0 - alpha) * orig_rgb.astype(np.float32) + alpha * heat_rgb.astype(np.float32), 0, 255)
            )

            heat_buf = io.BytesIO()
            Image.fromarray(heat_rgb).save(heat_buf, format="PNG", optimize=True)

            overlay_buf = io.BytesIO()
            Image.fromarray(overlay_rgb).save(overlay_buf, format="PNG", optimize=True)

            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            return GradCAMOutput(
                target_class=target_class,
                target_layer=layer_name,
                heatmap_png=heat_buf.getvalue(),
                overlay_png=overlay_buf.getvalue(),
                duration_ms=duration_ms,
            )
        finally:
            h_fwd.remove()
            h_bwd.remove()
            model.zero_grad(set_to_none=True)
            if device.type == "cuda":
                torch.cuda.empty_cache()

    async def generate(
        self,
        engine: InferenceEngine,
        original_image: Image.Image,
        input_tensor_cpu: torch.Tensor,
        target_index: int,
        target_class: str,
        letterbox: LetterboxMetadata,
        alpha: float = 0.45,
    ) -> GradCAMOutput:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(max(1, get_settings().gradcam_max_concurrency))
        async with self._semaphore:
            return await asyncio.to_thread(
                self.generate_sync,
                engine,
                original_image,
                input_tensor_cpu,
                target_index,
                target_class,
                letterbox,
                alpha,
            )


gradcam_engine = GradCAMEngine()
