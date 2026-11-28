from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database.base import get_db
from app.database.models import ReviewerAssignment, Screening, User
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import require_roles

router = APIRouter(prefix="/reviewer", tags=["Clinical Reviewer"])


class SubmitReviewRequest(BaseModel):
    agreement: Literal["AGREE", "DISAGREE", "UNCERTAIN"]
    review_notes: str = Field(min_length=3, max_length=2000)


@router.get("/screenings")
async def list_shared_screenings(
    db: Annotated[AsyncSession, Depends(get_db)],
    reviewer: Annotated[User, Depends(require_roles("reviewer", "admin"))],
):
    # Reviewers see ONLY explicitly shared screenings or those assigned to them
    stmt = (
        select(Screening)
        .options(selectinload(Screening.predictions), selectinload(Screening.quality_assessment))
        .where(
            Screening.deleted_at.is_(None),
            Screening.status == "COMPLETED",
            Screening.shared_for_review.is_(True),
        )
        .order_by(desc(Screening.created_at))
        .limit(50)
    )
    screenings = (await db.execute(stmt)).scalars().all()

    rev_res = await db.execute(
        select(ReviewerAssignment).where(ReviewerAssignment.reviewer_id == reviewer.id)
    )
    my_reviews = {r.screening_id: r for r in rev_res.scalars().all()}

    items = []
    for s in screenings:
        rev = my_reviews.get(s.id)
        items.append(
            {
                "id": s.id,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "outcome": s.outcome,
                "predicted_class": s.predicted_class,
                "calibrated_confidence": s.calibrated_confidence,
                "image_quality_status": s.image_quality_status,
                "body_site": s.body_site,
                "review_status": rev.review_status if rev else "PENDING_REVIEW",
                "agreement": rev.agreement if rev else None,
                "review_notes": rev.review_notes if rev else None,
                "reviewed_at": rev.reviewed_at.isoformat() if rev and rev.reviewed_at else None,
            }
        )
    return {
        "reviewer_notice": (
            "Reviewer role enables research review notes and agreement tracking. "
            "It does not represent independently verified clinical licensure."
        ),
        "items": items,
    }


@router.post("/screenings/{screening_id}/review")
async def submit_review(
    screening_id: str,
    payload: SubmitReviewRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    reviewer: Annotated[User, Depends(require_roles("reviewer", "admin"))],
):
    s_res = await db.execute(
        select(Screening).where(
            Screening.id == screening_id,
            Screening.deleted_at.is_(None),
            Screening.shared_for_review.is_(True),
        )
    )
    screening = s_res.scalar_one_or_none()
    if screening is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screening not found or not explicitly shared for review.",
        )

    existing_res = await db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.screening_id == screening_id,
            ReviewerAssignment.reviewer_id == reviewer.id,
        )
    )
    assignment = existing_res.scalar_one_or_none()
    now = datetime.now(UTC)
    if assignment is None:
        assignment = ReviewerAssignment(
            screening_id=screening_id,
            reviewer_id=reviewer.id,
            review_status="REVIEWED",
            agreement=payload.agreement,
            review_notes=payload.review_notes.strip(),
            reviewed_at=now,
        )
        db.add(assignment)
    else:
        assignment.review_status = "REVIEWED"
        assignment.agreement = payload.agreement
        assignment.review_notes = payload.review_notes.strip()
        assignment.reviewed_at = now

    await record_audit(
        db,
        action="reviewer.submitted_review",
        resource_type="screening",
        resource_id=screening_id,
        actor_id=reviewer.id,
        actor_email=reviewer.email,
        metadata={"agreement": payload.agreement},
    )
    await db.commit()
    return {
        "screening_id": screening_id,
        "review_status": assignment.review_status,
        "agreement": assignment.agreement,
        "review_notes": assignment.review_notes,
        "reviewed_at": assignment.reviewed_at.isoformat() if assignment.reviewed_at else None,
    }


@router.get("/history")
async def reviewer_history(
    db: Annotated[AsyncSession, Depends(get_db)],
    reviewer: Annotated[User, Depends(require_roles("reviewer", "admin"))],
):
    stmt = (
        select(ReviewerAssignment)
        .where(ReviewerAssignment.reviewer_id == reviewer.id)
        .order_by(desc(ReviewerAssignment.reviewed_at))
        .limit(100)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "screening_id": r.screening_id,
                "review_status": r.review_status,
                "agreement": r.agreement,
                "review_notes": r.review_notes,
                "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
            }
            for r in rows
        ]
    }
