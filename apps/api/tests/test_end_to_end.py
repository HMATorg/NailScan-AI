from __future__ import annotations

import io
import os
import tempfile

import numpy as np
import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

# Use isolated temp SQLite DB & storage for test run
_tmp = tempfile.mkdtemp(prefix="nailscan_test_")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp}/test.db"
os.environ["LOCAL_STORAGE_PATH"] = f"{_tmp}/storage"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["APP_ENV"] = "test"

from app.database.base import AsyncSessionLocal, init_db
from app.database.seed import seed_database
from app.main import app
from app.modules.explainability.gradcam import gradcam_engine
from app.modules.inference.engine import inference_engine
from app.modules.quality.service import quality_engine


def _make_textured_jpeg(width: int = 360, height: int = 270, seed: int = 7) -> bytes:
    rng = np.random.default_rng(seed)
    arr = rng.integers(60, 210, size=(height, width, 3), dtype=np.uint8)
    # Add high-frequency structure so sharpness/contrast checks pass deterministically
    arr[::4, :, :] = np.clip(arr[::4, :, :].astype(int) + 30, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=92)
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
async def setup_runtime():
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_database(db)
    if not inference_engine.is_ready:
        inference_engine.initialize()
    yield


def test_quality_assessment_validation():
    # Rejects corrupted bytes
    q_bad, img_bad = quality_engine.assess(b"not-an-image")
    assert q_bad.status == "REJECTED"
    assert img_bad is None

    # Rejects tiny image
    tiny = io.BytesIO()
    Image.new("RGB", (64, 64), (120, 120, 120)).save(tiny, format="JPEG")
    q_tiny, _ = quality_engine.assess(tiny.getvalue())
    assert q_tiny.status == "REJECTED"

    # Accepts valid sharp textured image
    q_ok, img_ok = quality_engine.assess(_make_textured_jpeg())
    assert q_ok.status in ("ACCEPTED", "WARNING")
    assert img_ok is not None
    assert q_ok.nail_presence_validated is False


def test_real_model_inference_and_gradcam_alignment():
    raw = _make_textured_jpeg(width=360, height=270)
    _, img = quality_engine.assess(raw)
    assert img is not None

    out1 = inference_engine.predict_sync(img)
    out2 = inference_engine.predict_sync(img)

    # Repeated inference stability & probability normalization
    assert out1.predicted_class == out2.predicted_class
    assert abs(out1.calibrated_confidence - out2.calibrated_confidence) < 1e-6
    assert abs(sum(p.probability for p in out1.predictions) - 1.0) < 1e-4
    assert len(out1.predictions) == 6
    assert out1.outcome in ("PREDICTION_AVAILABLE", "UNCERTAIN_PREDICTION")

    # Grad-CAM spatial alignment with non-square original dimensions
    cam = gradcam_engine.generate_sync(
        inference_engine,
        img,
        out1.input_tensor,
        out1.predicted_index,
        out1.predicted_class,
        out1.letterbox,
    )
    heat_img = Image.open(io.BytesIO(cam.heatmap_png))
    overlay_img = Image.open(io.BytesIO(cam.overlay_png))
    assert heat_img.size == (360, 270)
    assert overlay_img.size == (360, 270)


@pytest.mark.asyncio
async def test_full_end_to_end_screening_security_and_reports():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Health & research evaluation
        r_live = await client.get("/api/v1/health/live")
        assert r_live.status_code == 200
        r_ready = await client.get("/api/v1/health/ready")
        assert r_ready.status_code == 200
        assert r_ready.json()["model_runtime"]["ready"] is True

        r_eval = await client.get("/api/v1/models/evaluation")
        assert r_eval.status_code == 200
        eval_json = r_eval.json()
        assert eval_json["champion_architecture"] == "densenet201"
        assert eval_json["external_validation_metrics"] is None

        # 2. Register User A & User B
        reg_a = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "alice@example.com",
                "password": "StrongPassword123!",
                "display_name": "Alice Researcher",
            },
        )
        assert reg_a.status_code == 201
        token_a = reg_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        reg_b = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "bob@example.com",
                "password": "StrongPassword123!",
                "display_name": "Bob Outsider",
            },
        )
        assert reg_b.status_code == 201
        token_b = reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # 3. Create screening with idempotency key
        c1 = await client.post(
            "/api/v1/screenings",
            headers={**headers_a, "Idempotency-Key": "idem-key-001"},
            json={"consent_granted": True, "body_site": "Right index fingernail"},
        )
        assert c1.status_code == 201
        sid = c1.json()["id"]

        c2 = await client.post(
            "/api/v1/screenings",
            headers={**headers_a, "Idempotency-Key": "idem-key-001"},
            json={"consent_granted": True, "body_site": "Right index fingernail"},
        )
        assert c2.json()["id"] == sid

        # 4. Upload image & run real analysis (sync=True for deterministic test)
        jpeg = _make_textured_jpeg()
        up = await client.post(
            f"/api/v1/screenings/{sid}/image",
            headers=headers_a,
            files={"file": ("nail.jpg", jpeg, "image/jpeg")},
        )
        assert up.status_code == 200
        assert up.json()["accepted"] is True

        an = await client.post(
            f"/api/v1/screenings/{sid}/analyze",
            headers=headers_a,
            json={"generate_gradcam": True, "sync": True},
        )
        assert an.status_code == 200
        result = an.json()
        assert result["status"] == "COMPLETED"
        assert result["predicted_class"] in inference_engine.classes
        assert result["explanation"]["status"] == "COMPLETED"

        # 5. Ownership enforcement: User B MUST receive 403
        unauth = await client.get(f"/api/v1/screenings/{sid}", headers=headers_b)
        assert unauth.status_code == 403
        unauth_media = await client.get(f"/api/v1/screenings/{sid}/media/original", headers=headers_b)
        assert unauth_media.status_code == 403

        # 6. Media & PDF Report download for Owner A
        media_orig = await client.get(f"/api/v1/screenings/{sid}/media/original", headers=headers_a)
        assert media_orig.status_code == 200
        media_cam = await client.get(f"/api/v1/screenings/{sid}/media/overlay", headers=headers_a)
        assert media_cam.status_code == 200

        pdf = await client.get(f"/api/v1/screenings/{sid}/report", headers=headers_a)
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF")

        # 7. History retrieval
        hist = await client.get("/api/v1/screenings", headers=headers_a)
        assert hist.status_code == 200
        assert hist.json()["total"] >= 1

        # 8. Share for review & Reviewer workflow
        sh = await client.patch(
            f"/api/v1/screenings/{sid}/share",
            headers=headers_a,
            json={"shared_for_review": True},
        )
        assert sh.status_code == 200

        rev_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "reviewer@nailscan.ai", "password": "ChangeMeReviewer123!"},
        )
        assert rev_login.status_code == 200
        headers_rev = {"Authorization": f"Bearer {rev_login.json()['access_token']}"}
        rev_post = await client.post(
            f"/api/v1/reviewer/screenings/{sid}/review",
            headers=headers_rev,
            json={"agreement": "AGREE", "review_notes": "Clear image and consistent attention map."},
        )
        assert rev_post.status_code == 200

        # 9. Admin analytics & audit logs
        adm_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@nailscan.ai", "password": "ChangeMeAdmin123!"},
        )
        assert adm_login.status_code == 200
        headers_adm = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}
        adm_an = await client.get("/api/v1/admin/analytics", headers=headers_adm)
        assert adm_an.status_code == 200
        assert adm_an.json()["completed_screenings"] >= 1

        # 10. Delete screening
        del_res = await client.delete(f"/api/v1/screenings/{sid}", headers=headers_a)
        assert del_res.status_code == 200
        gone = await client.get(f"/api/v1/screenings/{sid}", headers=headers_a)
        assert gone.status_code == 404
