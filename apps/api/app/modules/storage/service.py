from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from PIL import Image

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("storage")


def strip_exif_and_encode(image: Image.Image, fmt: str = "JPEG", quality: int = 92) -> tuple[bytes, str]:
    """Re-encode image without EXIF metadata for privacy."""
    clean = Image.new("RGB", image.size)
    clean.paste(image.convert("RGB"))
    buf = io.BytesIO()
    if fmt.upper() == "PNG":
        clean.save(buf, format="PNG", optimize=True)
        return buf.getvalue(), "image/png"
    clean.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue(), "image/jpeg"


class StorageService:
    """Private object storage abstraction supporting S3/MinIO and private local filesystem."""

    def __init__(self) -> None:
        self._s3_client = None

    def _get_s3(self):
        if self._s3_client is None:
            s = get_settings()
            self._s3_client = boto3.client(
                "s3",
                endpoint_url=s.s3_endpoint_url,
                aws_access_key_id=s.s3_access_key,
                aws_secret_access_key=s.s3_secret_key,
                region_name=s.s3_region,
            )
            try:
                self._s3_client.head_bucket(Bucket=s.s3_bucket)
            except ClientError:
                try:
                    self._s3_client.create_bucket(Bucket=s.s3_bucket)
                except Exception as exc:
                    logger.warning("s3_bucket_create_warning", error=str(exc))
        return self._s3_client

    def generate_key(self, prefix: str, extension: str) -> str:
        ext = extension.lstrip(".")
        return f"{prefix}/{uuid.uuid4().hex}.{ext}"

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str:
        s = get_settings()
        checksum = hashlib.sha256(data).hexdigest()
        if s.storage_backend == "s3":
            self._get_s3().put_object(
                Bucket=s.s3_bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        else:
            target = (s.resolved_storage_dir / key).resolve()
            if not str(target).startswith(str(s.resolved_storage_dir.resolve())):
                raise ValueError("Invalid storage key path.")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return checksum

    def get_bytes(self, key: str) -> bytes:
        s = get_settings()
        if s.storage_backend == "s3":
            resp = self._get_s3().get_object(Bucket=s.s3_bucket, Key=key)
            return resp["Body"].read()
        target = (s.resolved_storage_dir / key).resolve()
        if not str(target).startswith(str(s.resolved_storage_dir.resolve())):
            raise ValueError("Invalid storage key path.")
        if not target.exists():
            raise FileNotFoundError(f"Storage object not found: {key}")
        return target.read_bytes()

    def delete_key(self, key: str) -> None:
        s = get_settings()
        if s.storage_backend == "s3":
            try:
                self._get_s3().delete_object(Bucket=s.s3_bucket, Key=key)
            except Exception as exc:
                logger.warning("s3_delete_failed", key=key, error=str(exc))
        else:
            target = (s.resolved_storage_dir / key).resolve()
            if str(target).startswith(str(s.resolved_storage_dir.resolve())) and target.exists():
                target.unlink(missing_ok=True)


storage_service = StorageService()
