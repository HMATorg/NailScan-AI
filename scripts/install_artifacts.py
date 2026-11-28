"""
Install and verify NailScan-AI trained model artifacts from nailscan_persistent_v4.zip.
Checks SHA-256 integrity, rejects unsafe archive paths and symlinks, and extracts
into artifacts/models, artifacts/evaluation, and artifacts/manifests.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ARCHIVE = (
    ROOT
    / "NailScan-AI-20261128T120633Z-1-001"
    / "NailScan-AI"
    / "Training_Artifacts"
    / "nailscan_persistent_v4.zip"
)
DEFAULT_SHA256 = DEFAULT_ARCHIVE.with_suffix(".sha256")
DEFAULT_MANIFEST = DEFAULT_ARCHIVE.with_suffix(".manifest.json")

ARTIFACTS_DIR = ROOT / "artifacts"
INCOMING_DIR = ARTIFACTS_DIR / "incoming"
MODELS_DIR = ARTIFACTS_DIR / "models"
EVAL_DIR = ARTIFACTS_DIR / "evaluation"
MANIFESTS_DIR = ARTIFACTS_DIR / "manifests"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_and_extract(archive_path: Path, sha256_path: Path | None = None) -> dict:
    if not archive_path.exists():
        raise FileNotFoundError(f"Archive not found: {archive_path}")

    actual_sha = sha256_file(archive_path)
    expected_sha = None
    if sha256_path and sha256_path.exists():
        raw = sha256_path.read_text(encoding="utf-8").strip()
        expected_sha = raw.split()[0].lower()
        if actual_sha.lower() != expected_sha:
            raise ValueError(
                f"SHA-256 mismatch! Expected {expected_sha}, got {actual_sha}"
            )

    for d in (INCOMING_DIR, MODELS_DIR, EVAL_DIR, MANIFESTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    extracted_files: list[dict] = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise ValueError(f"Corrupted ZIP entry: {bad}")

        for info in zf.infolist():
            name = info.filename
            norm = name.replace("\\", "/")
            if norm.startswith("/") or ".." in norm.split("/") or ":" in norm:
                raise ValueError(f"Unsafe archive path rejected: {name}")
            mode = info.external_attr >> 16
            if (mode & 0o170000) == 0o120000:
                raise ValueError(f"Unexpected symlink rejected: {name}")
            if info.is_dir():
                continue

            parts = norm.split("/")
            if parts[0] == "models":
                target = MODELS_DIR / Path(*parts[1:])
            elif parts[0] == "results":
                target = EVAL_DIR / Path(*parts[1:])
            elif parts[0] == "splits":
                target = MANIFESTS_DIR / "splits" / Path(*parts[1:])
            else:
                target = MANIFESTS_DIR / Path(*parts)

            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)

            extracted_files.append(
                {
                    "archive_path": norm,
                    "installed_path": str(target.relative_to(ROOT)).replace("\\", "/"),
                    "size_bytes": target.stat().st_size,
                    "sha256": sha256_file(target),
                }
            )

    if DEFAULT_MANIFEST.exists():
        shutil.copy2(DEFAULT_MANIFEST, MANIFESTS_DIR / DEFAULT_MANIFEST.name)

    inventory = {
        "archive_name": archive_path.name,
        "archive_sha256": actual_sha,
        "sha256_verified": expected_sha is not None and actual_sha == expected_sha,
        "total_files": len(extracted_files),
        "files": extracted_files,
    }
    inv_path = ROOT / "docs" / "ARTIFACT_INVENTORY.json"
    inv_path.parent.mkdir(parents=True, exist_ok=True)
    inv_path.write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    return inventory


if __name__ == "__main__":
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ARCHIVE
    sha = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_SHA256
    inv = verify_and_extract(archive, sha if sha.exists() else None)
    print(
        f"Installed {inv['total_files']} artifacts from {inv['archive_name']} "
        f"(sha256_verified={inv['sha256_verified']})"
    )
