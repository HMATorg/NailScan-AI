from __future__ import annotations

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import timm
import torch
from PIL import Image, ImageOps

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("inference")

ABSTENTION_MESSAGE = (
    "The AI could not provide a sufficiently confident screening result. "
    "Consider capturing a clearer image or consulting a qualified healthcare professional."
)

SUPPORTED_ARCHITECTURES = {
    "densenet201": "features.norm5",
    "resnet50": "layer4",
    "efficientnetv2_s": "conv_head",
}


@dataclass(frozen=True)
class LetterboxMetadata:
    orig_w: int
    orig_h: int
    side: int
    pad_left: int
    pad_top: int
    target_size: int


@dataclass
class PredictionItem:
    class_index: int
    class_label: str
    probability: float
    ranking: int


@dataclass
class InferenceOutput:
    outcome: str  # PREDICTION_AVAILABLE | UNCERTAIN_PREDICTION
    predicted_class: str
    predicted_index: int
    calibrated_confidence: float
    predictions: list[PredictionItem]
    temperature: float
    confidence_threshold: float
    abstained: bool
    abstention_message: str | None
    duration_ms: int
    architecture: str
    model_version: str
    device: str
    letterbox: LetterboxMetadata
    input_tensor: torch.Tensor  # Detached CPU tensor for optional Grad-CAM


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class InferenceEngine:
    """Singleton model runtime isolated behind a clean service contract."""

    def __init__(self) -> None:
        self._model: torch.nn.Module | None = None
        self._device: torch.device = torch.device("cpu")
        self._config: dict[str, Any] = {}
        self._class_mapping: dict[str, Any] = {}
        self._classes: list[str] = []
        self._architecture: str = ""
        self._model_version: str = ""
        self._checkpoint_path: Path | None = None
        self._checkpoint_sha256: str = ""
        self._ready: bool = False
        self._load_error: str | None = None
        self._semaphore: asyncio.Semaphore | None = None

    @property
    def is_ready(self) -> bool:
        return self._ready and self._model is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    @property
    def architecture(self) -> str:
        return self._architecture

    @property
    def model_version(self) -> str:
        return self._model_version

    @property
    def classes(self) -> list[str]:
        return list(self._classes)

    @property
    def config(self) -> dict[str, Any]:
        return dict(self._config)

    @property
    def device(self) -> torch.device:
        return self._device

    @property
    def checkpoint_sha256(self) -> str:
        return self._checkpoint_sha256

    @property
    def model(self) -> torch.nn.Module:
        if self._model is None:
            raise RuntimeError("Inference model is not initialized.")
        return self._model

    def _select_device(self) -> torch.device:
        settings = get_settings()
        pref = settings.inference_device
        if pref == "cpu":
            return torch.device("cpu")
        if pref == "cuda":
            if torch.cuda.is_available():
                return torch.device("cuda")
            logger.warning("cuda_requested_but_unavailable_falling_back_to_cpu")
            return torch.device("cpu")
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def initialize(
        self,
        checkpoint_path: Path | None = None,
        architecture_override: str | None = None,
        version_label: str | None = None,
        expected_sha256: str | None = None,
    ) -> None:
        settings = get_settings()
        models_dir = settings.resolved_artifacts_dir / "models"
        config_path = models_dir / "inference_config.json"
        mapping_path = models_dir / "class_mapping.json"
        ckpt_path = checkpoint_path or (models_dir / "champion_cnn.pth")

        self._semaphore = asyncio.Semaphore(max(1, settings.inference_max_concurrency))

        try:
            if not config_path.exists():
                raise FileNotFoundError(f"Missing inference_config.json at {config_path}")
            if not mapping_path.exists():
                raise FileNotFoundError(f"Missing class_mapping.json at {mapping_path}")
            if not ckpt_path.exists():
                raise FileNotFoundError(f"Missing checkpoint at {ckpt_path}")

            # Ensure checkpoint resides within trusted artifacts directory
            resolved_ckpt = ckpt_path.resolve()
            resolved_models_dir = models_dir.resolve()
            if not str(resolved_ckpt).startswith(str(resolved_models_dir)):
                raise ValueError("Checkpoint path must reside inside the trusted artifacts/models directory.")

            config = json.loads(config_path.read_text(encoding="utf-8"))
            mapping = json.loads(mapping_path.read_text(encoding="utf-8"))

            classes = mapping["classes"]
            if classes != config["classes"]:
                raise ValueError("Mismatch between class_mapping.json and inference_config.json classes.")

            arch = architecture_override or config["architecture"]
            if arch not in SUPPORTED_ARCHITECTURES:
                raise ValueError(f"Unsupported architecture: {arch}")

            actual_sha = sha256_file(resolved_ckpt)
            if expected_sha256 and actual_sha.lower() != expected_sha256.lower():
                raise ValueError(
                    f"Checkpoint SHA-256 mismatch: expected {expected_sha256}, got {actual_sha}"
                )

            device = self._select_device()
            raw_ckpt = torch.load(resolved_ckpt, map_location=device, weights_only=True)
            timm_name = (
                raw_ckpt.get("timm_name", arch)
                if isinstance(raw_ckpt, dict)
                else arch
            )
            state_dict = (
                raw_ckpt["state_dict"]
                if isinstance(raw_ckpt, dict) and "state_dict" in raw_ckpt
                else raw_ckpt
            )
            model = timm.create_model(timm_name, pretrained=False, num_classes=len(classes))
            model.load_state_dict(state_dict, strict=True)
            model.to(device)
            model.eval()

            # Verify output shape matches num_classes via warm-up forward pass
            size = int(config["preprocessing"]["size"])
            with torch.inference_mode():
                dummy = torch.zeros((1, 3, size, size), dtype=torch.float32, device=device)
                out = model(dummy)
                if out.shape != (1, len(classes)):
                    raise ValueError(
                        f"Model output shape {tuple(out.shape)} does not match {len(classes)} classes."
                    )

            self._model = model
            self._device = device
            self._config = config
            self._class_mapping = mapping
            self._classes = classes
            self._architecture = arch
            self._model_version = version_label or f"nailscan-{arch}-v4"
            self._checkpoint_path = resolved_ckpt
            self._checkpoint_sha256 = actual_sha
            self._ready = True
            self._load_error = None
            logger.info(
                "inference_engine_initialized",
                architecture=arch,
                model_version=self._model_version,
                device=str(device),
                num_classes=len(classes),
                sha256=actual_sha[:16],
            )
        except Exception as exc:
            self._ready = False
            self._load_error = str(exc)
            logger.error("inference_engine_init_failed", error=str(exc))
            raise

    def preprocess(self, image: Image.Image) -> tuple[torch.Tensor, LetterboxMetadata]:
        """Frozen preprocessing matching inference_config.json (`square_pad_128_bicubic`)."""
        pre = self._config["preprocessing"]
        if pre.get("exif_transpose", True):
            image = ImageOps.exif_transpose(image)
        if image.mode != pre.get("color", "RGB"):
            image = image.convert(pre.get("color", "RGB"))

        orig_w, orig_h = image.size
        size = int(pre["size"])
        side = max(orig_w, orig_h)
        pad_left = (side - orig_w) // 2
        pad_top = (side - orig_h) // 2

        canvas = Image.new("RGB", (side, side), (128, 128, 128))
        canvas.paste(image, (pad_left, pad_top))
        resized = canvas.resize((size, size), Image.Resampling.BICUBIC)

        arr = np.asarray(resized, dtype=np.float32) / 255.0
        mean = np.asarray(pre["mean"], dtype=np.float32)
        std = np.asarray(pre["std"], dtype=np.float32)
        arr = (arr - mean) / std
        # HWC -> CHW -> NCHW
        tensor = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0).contiguous()
        meta = LetterboxMetadata(
            orig_w=orig_w,
            orig_h=orig_h,
            side=side,
            pad_left=pad_left,
            pad_top=pad_top,
            target_size=size,
        )
        return tensor, meta

    def predict_sync(self, image: Image.Image) -> InferenceOutput:
        if not self.is_ready:
            raise RuntimeError(f"Inference engine not ready: {self._load_error or 'not initialized'}")

        t0 = time.perf_counter()
        cpu_tensor, meta = self.preprocess(image)
        x = cpu_tensor.to(self._device)

        with torch.inference_mode():
            logits = self._model(x)
            temperature = float(self._config["temperature"])
            scaled_logits = logits / temperature
            probs = torch.softmax(scaled_logits, dim=-1).squeeze(0).detach().cpu().numpy()

        prob_sum = float(probs.sum())
        if abs(prob_sum - 1.0) > 1e-3:
            raise RuntimeError(f"Calibrated probability vector sum invalid: {prob_sum}")

        order = np.argsort(-probs)
        predictions = [
            PredictionItem(
                class_index=int(idx),
                class_label=self._classes[int(idx)],
                probability=float(probs[int(idx)]),
                ranking=rank + 1,
            )
            for rank, idx in enumerate(order)
        ]

        top = predictions[0]
        threshold = float(self._config["confidence_threshold"])
        abstain_all = bool(self._config.get("abstain_all", False))
        abstained = abstain_all or (top.probability < threshold)
        outcome = "UNCERTAIN_PREDICTION" if abstained else "PREDICTION_AVAILABLE"
        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))

        return InferenceOutput(
            outcome=outcome,
            predicted_class=top.class_label,
            predicted_index=top.class_index,
            calibrated_confidence=top.probability,
            predictions=predictions,
            temperature=temperature,
            confidence_threshold=threshold,
            abstained=abstained,
            abstention_message=ABSTENTION_MESSAGE if abstained else None,
            duration_ms=duration_ms,
            architecture=self._architecture,
            model_version=self._model_version,
            device=str(self._device),
            letterbox=meta,
            input_tensor=cpu_tensor,
        )

    async def predict(self, image: Image.Image) -> InferenceOutput:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(max(1, get_settings().inference_max_concurrency))
        async with self._semaphore:
            return await asyncio.to_thread(self.predict_sync, image)


inference_engine = InferenceEngine()
