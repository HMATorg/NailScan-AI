from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings

QUALITY_ENGINE_VERSION = "1.0.0"

# Protect against decompression bombs (e.g., 40MP limit)
Image.MAX_IMAGE_PIXELS = 40_000_000

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


@dataclass
class QualityCheckItem:
    name: str
    status: str  # PASS, WARNING, FAIL
    measured: Any
    threshold: Any
    guidance: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "measured": self.measured,
            "threshold": self.threshold,
            "guidance": self.guidance,
        }


@dataclass
class QualityAssessmentResult:
    status: str  # ACCEPTED, WARNING, REJECTED
    engine_version: str = QUALITY_ENGINE_VERSION
    width: int = 0
    height: int = 0
    mime_type: str = "application/octet-stream"
    size_bytes: int = 0
    checks: list[QualityCheckItem] = field(default_factory=list)
    guidance: list[str] = field(default_factory=list)
    nail_presence_validated: bool = False
    limitation_note: str = (
        "Technical image quality checks do not verify that a human nail is present in the photograph."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "engine_version": self.engine_version,
            "width": self.width,
            "height": self.height,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "checks": [c.to_dict() for c in self.checks],
            "guidance": self.guidance,
            "nail_presence_validated": self.nail_presence_validated,
            "limitation_note": self.limitation_note,
        }


class ImageQualityEngine:
    """Deterministic image quality assessment with configurable thresholds.
    Extensible interface for future nail segmentation or OOD detection modules.
    """

    def assess(self, raw_bytes: bytes) -> tuple[QualityAssessmentResult, Image.Image | None]:
        settings = get_settings()
        size_bytes = len(raw_bytes)
        checks: list[QualityCheckItem] = []
        guidance: list[str] = []

        if size_bytes == 0:
            checks.append(
                QualityCheckItem("file_size", "FAIL", 0, f"1..{settings.max_upload_size_bytes}", "Uploaded file is empty.")
            )
            return QualityAssessmentResult(
                status="REJECTED",
                size_bytes=0,
                checks=checks,
                guidance=["The uploaded file is empty. Please capture or select a valid image."],
            ), None

        if size_bytes > settings.max_upload_size_bytes:
            checks.append(
                QualityCheckItem(
                    "file_size",
                    "FAIL",
                    size_bytes,
                    f"<= {settings.max_upload_size_bytes}",
                    "Image file exceeds maximum allowed size.",
                )
            )
            return QualityAssessmentResult(
                status="REJECTED",
                size_bytes=size_bytes,
                checks=checks,
                guidance=[f"Image exceeds the {settings.max_upload_size_bytes // (1024 * 1024)} MB limit."],
            ), None

        checks.append(
            QualityCheckItem("file_size", "PASS", size_bytes, f"<= {settings.max_upload_size_bytes}")
        )

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img_probe:
                img_format = (img_probe.format or "").upper()
                img_probe.verify()
        except Image.DecompressionBombError:
            checks.append(
                QualityCheckItem("decompression_safety", "FAIL", "exceeded", f"<= {Image.MAX_IMAGE_PIXELS} px")
            )
            return QualityAssessmentResult(
                status="REJECTED",
                size_bytes=size_bytes,
                checks=checks,
                guidance=["Image resolution exceeds safe processing limits."],
            ), None
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            checks.append(
                QualityCheckItem("image_integrity", "FAIL", "corrupted_or_invalid", "valid JPEG/PNG/WEBP")
            )
            return QualityAssessmentResult(
                status="REJECTED",
                size_bytes=size_bytes,
                checks=checks,
                guidance=["The file is corrupted or not a supported image format (JPEG, PNG, or WebP)."],
            ), None

        if img_format not in ALLOWED_FORMATS:
            checks.append(
                QualityCheckItem("image_format", "FAIL", img_format or "UNKNOWN", sorted(ALLOWED_FORMATS))
            )
            return QualityAssessmentResult(
                status="REJECTED",
                size_bytes=size_bytes,
                checks=checks,
                guidance=["Unsupported image format. Please upload a JPEG, PNG, or WebP image."],
            ), None

        mime_map = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
        mime_type = mime_map[img_format]
        checks.append(QualityCheckItem("image_format", "PASS", img_format, sorted(ALLOWED_FORMATS)))

        # Re-open after verify(), apply EXIF orientation, and validate channels
        try:
            img = Image.open(io.BytesIO(raw_bytes))
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA", "L", "P", "CMYK"):
                checks.append(QualityCheckItem("color_channels", "FAIL", img.mode, "RGB-compatible"))
                return QualityAssessmentResult(
                    status="REJECTED",
                    mime_type=mime_type,
                    size_bytes=size_bytes,
                    checks=checks,
                    guidance=[f"Unsupported color mode ({img.mode}). Please upload a standard color photograph."],
                ), None
            if img.mode != "RGB":
                img = img.convert("RGB")
            checks.append(QualityCheckItem("color_channels", "PASS", "RGB", "RGB"))
        except Exception:
            checks.append(QualityCheckItem("decode", "FAIL", "error", "decodable RGB image"))
            return QualityAssessmentResult(
                status="REJECTED",
                mime_type=mime_type,
                size_bytes=size_bytes,
                checks=checks,
                guidance=["Could not decode image pixels. Please retake or export the image again."],
            ), None

        width, height = img.size
        has_fail = False
        has_warn = False

        # 1. Dimensions check
        if width < settings.quality_min_width or height < settings.quality_min_height:
            has_fail = True
            msg = (
                f"Image resolution ({width}x{height}) is too small. "
                f"Minimum required is {settings.quality_min_width}x{settings.quality_min_height}px."
            )
            checks.append(
                QualityCheckItem(
                    "dimensions",
                    "FAIL",
                    f"{width}x{height}",
                    f">= {settings.quality_min_width}x{settings.quality_min_height}",
                    msg,
                )
            )
            guidance.append(msg)
        elif width < settings.quality_warn_width or height < settings.quality_warn_height:
            has_warn = True
            msg = f"Image resolution ({width}x{height}) is below recommended {settings.quality_warn_width}x{settings.quality_warn_height}px."
            checks.append(
                QualityCheckItem(
                    "dimensions",
                    "WARNING",
                    f"{width}x{height}",
                    f">= {settings.quality_warn_width}x{settings.quality_warn_height}",
                    msg,
                )
            )
            guidance.append(msg)
        else:
            checks.append(
                QualityCheckItem(
                    "dimensions",
                    "PASS",
                    f"{width}x{height}",
                    f">= {settings.quality_warn_width}x{settings.quality_warn_height}",
                )
            )

        # Convert to numpy for OpenCV quality metrics
        rgb = np.array(img)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

        # 2. Blur estimation (variance of Laplacian)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if lap_var < settings.quality_min_blur_var:
            has_fail = True
            msg = "Image appears severely out of focus or blurry. Hold the camera steady and tap to focus on the nail."
            checks.append(
                QualityCheckItem("blur_sharpness", "FAIL", round(lap_var, 2), f">= {settings.quality_min_blur_var}", msg)
            )
            guidance.append(msg)
        elif lap_var < settings.quality_warn_blur_var:
            has_warn = True
            msg = "Image may be slightly soft. For clearer results, refocus closer to the nail plate."
            checks.append(
                QualityCheckItem(
                    "blur_sharpness", "WARNING", round(lap_var, 2), f">= {settings.quality_warn_blur_var}", msg
                )
            )
            guidance.append(msg)
        else:
            checks.append(
                QualityCheckItem("blur_sharpness", "PASS", round(lap_var, 2), f">= {settings.quality_warn_blur_var}")
            )

        # 3. Exposure / brightness
        mean_brightness = float(gray.mean())
        if mean_brightness < settings.quality_min_brightness:
            has_fail = True
            msg = "Image is too dark (underexposed). Move to a brighter area or use soft indirect lighting."
            checks.append(
                QualityCheckItem(
                    "illumination",
                    "FAIL",
                    round(mean_brightness, 2),
                    f"{settings.quality_min_brightness}..{settings.quality_max_brightness}",
                    msg,
                )
            )
            guidance.append(msg)
        elif mean_brightness > settings.quality_max_brightness:
            has_fail = True
            msg = "Image is overexposed or washed out. Avoid direct flash glare on the nail surface."
            checks.append(
                QualityCheckItem(
                    "illumination",
                    "FAIL",
                    round(mean_brightness, 2),
                    f"{settings.quality_min_brightness}..{settings.quality_max_brightness}",
                    msg,
                )
            )
            guidance.append(msg)
        elif (
            mean_brightness < settings.quality_warn_min_brightness
            or mean_brightness > settings.quality_warn_max_brightness
        ):
            has_warn = True
            msg = "Lighting is slightly uneven. Even, indirect daylight provides the clearest view."
            checks.append(
                QualityCheckItem(
                    "illumination",
                    "WARNING",
                    round(mean_brightness, 2),
                    f"{settings.quality_warn_min_brightness}..{settings.quality_warn_max_brightness}",
                    msg,
                )
            )
            guidance.append(msg)
        else:
            checks.append(
                QualityCheckItem(
                    "illumination",
                    "PASS",
                    round(mean_brightness, 2),
                    f"{settings.quality_warn_min_brightness}..{settings.quality_warn_max_brightness}",
                )
            )

        # 4. Contrast (standard deviation of grayscale intensity)
        contrast = float(gray.std())
        if contrast < settings.quality_min_contrast:
            has_fail = True
            msg = "Image has extremely low contrast and lacks visible detail."
            checks.append(
                QualityCheckItem("contrast", "FAIL", round(contrast, 2), f">= {settings.quality_min_contrast}", msg)
            )
            guidance.append(msg)
        elif contrast < settings.quality_warn_contrast:
            has_warn = True
            msg = "Image contrast is modest; ensure clear separation between the nail and background."
            checks.append(
                QualityCheckItem("contrast", "WARNING", round(contrast, 2), f">= {settings.quality_warn_contrast}", msg)
            )
            guidance.append(msg)
        else:
            checks.append(
                QualityCheckItem("contrast", "PASS", round(contrast, 2), f">= {settings.quality_warn_contrast}")
            )

        # 5. Compression artifact heuristic (bytes per pixel for JPEG)
        bpp = size_bytes / max(width * height, 1)
        if img_format == "JPEG" and bpp < 0.04:
            has_warn = True
            msg = "High JPEG compression detected; consider capturing at higher quality."
            checks.append(QualityCheckItem("compression", "WARNING", round(bpp, 4), ">= 0.04 bytes/px", msg))
            guidance.append(msg)
        else:
            checks.append(QualityCheckItem("compression", "PASS", round(bpp, 4), ">= 0.04 bytes/px"))

        overall = "REJECTED" if has_fail else ("WARNING" if has_warn else "ACCEPTED")
        return QualityAssessmentResult(
            status=overall,
            width=width,
            height=height,
            mime_type=mime_type,
            size_bytes=size_bytes,
            checks=checks,
            guidance=guidance,
        ), img


quality_engine = ImageQualityEngine()
